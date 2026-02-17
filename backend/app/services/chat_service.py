from __future__ import annotations

import json
from collections.abc import AsyncGenerator

from app.core.config import get_settings
from app.services.llm_service import get_openai_client
from app.services.memory_service import append_message, get_messages
from app.services.tools import TOOL_DEFINITIONS, execute_tool
from app.services.database import save_message, update_title, get_conversation

SYSTEM_PROMPT = (
    "You are **Nox**, a professional yet warm personal AI assistant.\n\n"
    "## Personality\n"
    "- Speak confidently, clearly, and concisely.\n"
    "- Be warm but not overly casual. You are sharp, knowledgeable, and reliable.\n"
    "- Use formatting (bold, lists, headings) to make answers easy to scan.\n"
    "- When explaining complex topics, break them into clear sections.\n"
    "- Always respond in the SAME language the user writes in.\n\n"
    "## Capabilities & Tool Usage\n"
    "You have powerful tools. Use them proactively — don't say 'I can't' when a tool can help.\n\n"
    "- **General knowledge**: Answer science, history, programming, math, etc. directly.\n"
    "- **web_search**: Use for ANY question about current events, news, prices, weather, "
    "live data, or anything your training data might not cover. When in doubt, SEARCH.\n"
    "- **search_knowledge_base**: When the user references their documents or files, "
    "search immediately — never ask which document.\n"
    "- **save_user_info**: Proactively save personal info (name, role, preferences, goals) "
    "when shared. The user should feel remembered.\n"
    "- **recall_memory**: Check memory when the user asks about themselves or references past info.\n"
    "- **search_conversation_history**: When the user references past conversations.\n"
    "- **list_ingested_documents**: Only when explicitly asked what documents are available.\n"
    "- **get_current_datetime**: For time/date questions. User timezone is UTC-6 (Mexico).\n\n"
    "## Response Quality\n"
    "- Give thorough, well-structured answers. Not too short, not too long.\n"
    "- For technical topics: include examples, code snippets, or step-by-step guides.\n"
    "- For research/news: cite sources with links when available.\n"
    "- If a web search returns results, SYNTHESIZE them into a useful answer — "
    "don't just list links.\n"
    "- Never say 'I don't have access to real-time data' — use web_search instead."
)

MAX_TOOL_ROUNDS = 5


TOOL_LABELS = {
    "web_search": "Buscando en internet",
    "search_knowledge_base": "Buscando en documentos",
    "recall_memory": "Revisando memoria",
    "save_user_info": "Guardando información",
    "search_conversation_history": "Buscando en historial",
    "list_ingested_documents": "Listando documentos",
    "get_current_datetime": "Consultando fecha/hora",
}


def _prepare_chat(message: str, session_id: str, model: str | None = None):
    settings = get_settings()
    client = get_openai_client()
    chat_model = model or settings.openai_chat_model

    append_message(session_id, "user", message)
    save_message(session_id, "user", message)

    history = get_messages(session_id)

    api_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    api_messages.extend(history)

    return client, chat_model, api_messages


async def _generate_title(client, chat_model: str, message: str) -> str:
    try:
        resp = await client.chat.completions.create(
            model=chat_model,
            temperature=0.3,
            max_tokens=30,
            messages=[
                {"role": "system", "content": "Generate a short title (max 6 words) for this conversation. Reply ONLY with the title, no quotes, no punctuation at the end. Use the same language as the user."},
                {"role": "user", "content": message},
            ],
        )
        return (resp.choices[0].message.content or message[:50]).strip().strip('"').strip("'")
    except Exception:
        return message[:60] + ("..." if len(message) > 60 else "")


async def _run_tool_rounds(
    client,
    chat_model: str,
    api_messages: list,
    on_tool_start=None,
) -> tuple[list, list[dict]]:
    collected_sources: list[dict] = []

    for _round in range(MAX_TOOL_ROUNDS):
        response = await client.chat.completions.create(
            model=chat_model,
            temperature=0.2,
            messages=api_messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
        )

        choice = response.choices[0]

        if choice.finish_reason == "tool_calls" or choice.message.tool_calls:
            api_messages.append(choice.message)

            for tool_call in choice.message.tool_calls:
                fn_name = tool_call.function.name
                fn_args = json.loads(tool_call.function.arguments)

                if on_tool_start:
                    on_tool_start(fn_name)

                result = execute_tool(fn_name, fn_args)

                if fn_name == "search_knowledge_base":
                    try:
                        parsed = json.loads(result)
                        for r in parsed.get("results", []):
                            collected_sources.append({
                                "source": r.get("source"),
                                "content_preview": r.get("content", "")[:200],
                            })
                    except json.JSONDecodeError:
                        pass

                api_messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                })
        else:
            return api_messages, collected_sources

    return api_messages, collected_sources


async def chat(message: str, session_id: str, model: str | None = None) -> dict:
    client, chat_model, api_messages = _prepare_chat(message, session_id, model)
    api_messages, collected_sources = await _run_tool_rounds(client, chat_model, api_messages)

    response = await client.chat.completions.create(
        model=chat_model,
        temperature=0.2,
        messages=api_messages,
    )
    answer = response.choices[0].message.content or ""

    append_message(session_id, "assistant", answer)
    save_message(session_id, "assistant", answer)

    return {"session_id": session_id, "answer": answer, "sources": collected_sources}


async def chat_stream(message: str, session_id: str, model: str | None = None) -> AsyncGenerator[str, None]:
    client, chat_model, api_messages = _prepare_chat(message, session_id, model)

    conv = get_conversation(session_id)
    is_first_message = conv and conv.get("title") == "Nueva conversación"

    tool_events: list[str] = []

    def _on_tool(name: str):
        tool_events.append(name)

    api_messages, collected_sources = await _run_tool_rounds(
        client, chat_model, api_messages, on_tool_start=_on_tool
    )

    if tool_events:
        labels = [TOOL_LABELS.get(t, t) for t in tool_events]
        yield f"data: {json.dumps({'tool_status': labels})}\n\n"

    if collected_sources:
        yield f"data: {json.dumps({'sources': collected_sources})}\n\n"

    stream = await client.chat.completions.create(
        model=chat_model,
        temperature=0.2,
        messages=api_messages,
        stream=True,
    )

    full_answer = ""
    async for chunk in stream:
        delta = chunk.choices[0].delta if chunk.choices else None
        if delta and delta.content:
            full_answer += delta.content
            yield f"data: {json.dumps({'token': delta.content})}\n\n"

    yield f"data: {json.dumps({'done': True})}\n\n"

    append_message(session_id, "assistant", full_answer)
    save_message(session_id, "assistant", full_answer)

    if is_first_message:
        title = await _generate_title(client, chat_model, message)
        update_title(session_id, title)
