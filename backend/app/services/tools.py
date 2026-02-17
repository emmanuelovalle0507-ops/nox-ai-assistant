from __future__ import annotations

import json
from datetime import datetime, timezone

from app.services.rag_store import get_vectorstore, get_memory_store
from app.core.config import get_settings
import psycopg2


# ---------------------------------------------------------------------------
# Tool definitions (OpenAI function-calling schema)
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": (
                "Search the internal document knowledge base (RAG) for information "
                "relevant to a specific query. Use this when the user asks about content "
                "from uploaded documents."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query to find relevant document fragments.",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Number of results to return (default 4, max 10).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_ingested_documents",
            "description": (
                "List all unique document filenames that have been uploaded and ingested "
                "into the knowledge base. Use this when the user asks what documents are available."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_user_info",
            "description": (
                "Save important information about the user to persistent long-term memory. "
                "Use this when the user shares personal info like their name, preferences, "
                "role, team, or any fact they might want you to remember in future sessions. "
                "Write a clear, concise summary of what to remember."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "info": {
                        "type": "string",
                        "description": "A clear summary of the information to remember, e.g. 'The user's name is Carlos' or 'The user prefers responses in Spanish'.",
                    },
                },
                "required": ["info"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall_memory",
            "description": (
                "Search long-term memory for previously saved information about the user. "
                "Use this when the user asks something like 'what's my name?', 'do you remember me?', "
                "or any question that might be answered by previously saved personal info."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "What to search for in memory, e.g. 'user name' or 'user preferences'.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_conversation_history",
            "description": (
                "Search past conversation history for something discussed previously. "
                "Use this when the user asks 'what did we talk about X?', 'do you remember when I asked about Y?', "
                "or any question referring to past conversations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "What to search for in past conversations.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the internet for current, up-to-date information. "
                "Use this when the user asks about recent events, news, live data, "
                "or anything that requires real-time information not available in your training data."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query to look up on the web.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_datetime",
            "description": (
                "Get the current date and time. Use this when the user asks about "
                "the current date, time, day of the week, or any time-related question."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone_offset": {
                        "type": "integer",
                        "description": "UTC offset in hours (e.g. -6 for CST). Defaults to 0 (UTC).",
                    },
                },
                "required": [],
            },
        },
    },
]


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def _search_knowledge_base(query: str, top_k: int = 4) -> str:
    top_k = min(max(top_k, 1), 10)
    settings = get_settings()
    vs = get_vectorstore()
    retriever = vs.as_retriever(search_kwargs={"k": top_k})
    docs = retriever.invoke(query)

    if not docs:
        return json.dumps({"results": [], "message": "No relevant documents found."})

    results = []
    for d in docs:
        results.append({
            "source": (d.metadata or {}).get("source", "unknown"),
            "content": (d.page_content or "")[:500],
        })
    return json.dumps({"results": results}, ensure_ascii=False)


def _list_ingested_documents() -> str:
    settings = get_settings()
    try:
        conn = psycopg2.connect(settings.database_url_sync)
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT DISTINCT cmetadata->>'source' AS source,
                           COUNT(*) AS chunks
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = 'documents'
                      AND cmetadata->>'source' IS NOT NULL
                    GROUP BY cmetadata->>'source'
                    ORDER BY source
                """)
                rows = cur.fetchall()
        finally:
            conn.close()

        doc_list = [row[0] for row in rows]
        total_chunks = sum(row[1] for row in rows)

        return json.dumps(
            {
                "total_chunks": total_chunks,
                "total_documents": len(doc_list),
                "documents": doc_list,
                "message": f"The knowledge base contains {len(doc_list)} documents with {total_chunks} total fragments.",
            },
            ensure_ascii=False,
        )
    except Exception:
        return json.dumps({
            "total_chunks": 0,
            "total_documents": 0,
            "documents": [],
            "message": "No documents found in the knowledge base.",
        })


def _save_user_info(info: str) -> str:
    from langchain_core.documents import Document

    store = get_memory_store()
    doc = Document(
        page_content=info,
        metadata={"type": "user_info", "saved_at": datetime.now(timezone.utc).isoformat()},
    )
    store.add_documents([doc])
    return json.dumps({"status": "saved", "info": info})


def _recall_memory(query: str) -> str:
    store = get_memory_store()
    retriever = store.as_retriever(search_kwargs={"k": 3})
    docs = retriever.invoke(query)

    if not docs:
        return json.dumps({"results": [], "message": "No memories found."})

    results = []
    for d in docs:
        results.append({
            "info": d.page_content,
            "saved_at": (d.metadata or {}).get("saved_at", "unknown"),
        })
    return json.dumps({"results": results}, ensure_ascii=False)


def _search_conversation_history(query: str) -> str:
    from app.services.rag_store import get_conversation_store

    store = get_conversation_store()
    retriever = store.as_retriever(search_kwargs={"k": 5})
    docs = retriever.invoke(query)

    if not docs:
        return json.dumps({"results": [], "message": "No relevant past conversations found."})

    results = []
    for d in docs:
        meta = d.metadata or {}
        results.append({
            "role": meta.get("role", "unknown"),
            "content": (d.page_content or "")[:500],
            "session_id": meta.get("session_id", "unknown"),
            "created_at": meta.get("created_at", "unknown"),
        })
    return json.dumps({"results": results}, ensure_ascii=False)


def _web_search(query: str) -> str:
    from ddgs import DDGS

    try:
        ddgs = DDGS()
        raw = list(ddgs.text(query, max_results=8))

        if not raw:
            return json.dumps({
                "results": [],
                "query": query,
                "message": "No results found. Try rephrasing the query.",
            }, ensure_ascii=False)

        results = []
        for item in raw:
            results.append({
                "title": item.get("title", ""),
                "url": item.get("href", ""),
                "snippet": item.get("body", ""),
            })

        return json.dumps({
            "results": results,
            "query": query,
            "total": len(results),
            "instruction": "Synthesize these results into a clear, informative answer. Cite sources with [title](url) format.",
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"Web search failed: {str(e)}", "query": query})


def _get_current_datetime(timezone_offset: int = 0) -> str:
    from datetime import timedelta

    tz = timezone(timedelta(hours=timezone_offset))
    now = datetime.now(tz)
    return json.dumps({
        "datetime": now.isoformat(),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "day_of_week": now.strftime("%A"),
        "timezone": f"UTC{timezone_offset:+d}",
    })


# ---------------------------------------------------------------------------
# Dispatcher — called by chat_service when the LLM invokes a tool
# ---------------------------------------------------------------------------

TOOL_MAP = {
    "search_knowledge_base": _search_knowledge_base,
    "list_ingested_documents": _list_ingested_documents,
    "save_user_info": _save_user_info,
    "recall_memory": _recall_memory,
    "search_conversation_history": _search_conversation_history,
    "web_search": _web_search,
    "get_current_datetime": _get_current_datetime,
}


def execute_tool(name: str, arguments: dict) -> str:
    fn = TOOL_MAP.get(name)
    if fn is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        return fn(**arguments)
    except Exception as e:
        return json.dumps({"error": str(e)})
