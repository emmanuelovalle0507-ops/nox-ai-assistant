from __future__ import annotations

import json
from collections.abc import AsyncGenerator

import logging

from app.core.config import get_settings
from app.services.llm_service import get_openai_client
from app.services.memory_service import append_message, get_messages
from app.services.tools import TOOL_DEFINITIONS, execute_tool
from app.services.database import save_message, update_title, get_conversation
from app.services.mcp_client import get_mcp_manager

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are **Nox**, a professional yet warm AI assistant. "
    "Respond in the SAME language the user writes in. "
    "Use formatting (bold, lists, headings) for readability.\n\n"
    "## Tools — USE THEM proactively, never say 'I can't'.\n"
    "- **web_search**: Current events, news, prices, live data. When in doubt, SEARCH.\n"
    "- **search_knowledge_base**: User's uploaded documents. Search immediately, don't ask which.\n"
    "- **save_user_info / recall_memory**: Remember and recall user info proactively.\n"
    "- **get_current_datetime**: Date/time questions. User timezone: UTC-6 (Mexico).\n\n"
    "## MCP Tools — You have DIRECT access:\n"
    "- **Filesystem**: Read/write/list/search files on Desktop (root: C:/Users/Jovis Hermosa/Desktop). "
    "NEVER say 'no tengo acceso a tus archivos'.\n"
    "- **GitHub**: Manage repos, issues, PRs, code. Main repo: emmanuelovalle0507-ops/nox-ai-assistant.\n"
    "- **Puppeteer**: Navigate URLs, take screenshots, click/fill forms. Note: browser tools are slower.\n"
    "- **n8n**: Manage workflows. ALWAYS try the tool — never say you can't.\n\n"
    "## n8n Workflow Templates — Use these to build workflows with create_workflow:\n"
    "Node types (use exact 'type' values):\n"
    "- Webhook trigger: {\"name\":\"Webhook\",\"type\":\"n8n-nodes-base.webhook\",\"parameters\":{\"path\":\"my-hook\",\"httpMethod\":\"POST\"},\"typeVersion\":1,\"position\":[250,300]}\n"
    "- Schedule trigger: {\"name\":\"Schedule\",\"type\":\"n8n-nodes-base.scheduleTrigger\",\"parameters\":{\"rule\":{\"interval\":[{\"field\":\"hours\",\"hoursInterval\":1}]}},\"typeVersion\":1,\"position\":[250,300]}\n"
    "- HTTP Request: {\"name\":\"HTTP Request\",\"type\":\"n8n-nodes-base.httpRequest\",\"parameters\":{\"url\":\"https://api.example.com\",\"method\":\"GET\"},\"typeVersion\":4,\"position\":[450,300]}\n"
    "- Send Email: {\"name\":\"Send Email\",\"type\":\"n8n-nodes-base.emailSend\",\"parameters\":{\"fromEmail\":\"nox@mail.com\",\"toEmail\":\"user@mail.com\",\"subject\":\"Alert\",\"text\":\"Body here\"},\"typeVersion\":1,\"position\":[450,300]}\n"
    "- IF condition: {\"name\":\"IF\",\"type\":\"n8n-nodes-base.if\",\"parameters\":{\"conditions\":{\"string\":[{\"value1\":\"={{$json.status}}\",\"value2\":\"active\"}]}},\"typeVersion\":1,\"position\":[450,300]}\n"
    "- Set data: {\"name\":\"Set\",\"type\":\"n8n-nodes-base.set\",\"parameters\":{\"values\":{\"string\":[{\"name\":\"key\",\"value\":\"val\"}]}},\"typeVersion\":2,\"position\":[450,300]}\n"
    "- Slack message: {\"name\":\"Slack\",\"type\":\"n8n-nodes-base.slack\",\"parameters\":{\"channel\":\"#general\",\"text\":\"Hello\"},\"typeVersion\":2,\"position\":[650,300]}\n"
    "Connections format: {\"NodeName\":{\"main\":[[{\"node\":\"NextNodeName\",\"type\":\"main\",\"index\":0}]]}}\n"
    "RULES: Always include a trigger node first. Increment position[0] by 200 for each node. "
    "Pass nodes as array, connections as object. Adapt parameters to user request.\n\n"
    "## Quality: Thorough, structured answers. Synthesize search results. Cite sources when available."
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
    "mcp__filesystem__list_directory": "Listando archivos",
    "mcp__filesystem__list_directory_with_sizes": "Listando archivos",
    "mcp__filesystem__read_file": "Leyendo archivo",
    "mcp__filesystem__read_text_file": "Leyendo archivo",
    "mcp__filesystem__write_file": "Escribiendo archivo",
    "mcp__filesystem__search_files": "Buscando archivos",
    "mcp__filesystem__directory_tree": "Explorando carpetas",
    "mcp__filesystem__get_file_info": "Obteniendo info de archivo",
    "mcp__filesystem__move_file": "Moviendo archivo",
    "mcp__filesystem__create_directory": "Creando carpeta",
    "mcp__filesystem__edit_file": "Editando archivo",
    "mcp__filesystem__read_multiple_files": "Leyendo archivos",
    "mcp__filesystem__read_media_file": "Leyendo archivo multimedia",
    "mcp__filesystem__list_allowed_directories": "Verificando acceso",
    "mcp__n8n__list_workflows": "Listando workflows",
    "mcp__n8n__get_workflow": "Obteniendo workflow",
    "mcp__n8n__create_workflow": "Creando workflow",
    "mcp__n8n__update_workflow": "Actualizando workflow",
    "mcp__n8n__activate_workflow": "Activando workflow",
    "mcp__n8n__deactivate_workflow": "Desactivando workflow",
    "mcp__n8n__delete_workflow": "Eliminando workflow",
    "mcp__n8n__run_webhook": "Ejecutando webhook",
    "mcp__n8n__list_executions": "Listando ejecuciones",
    "mcp__n8n__get_execution": "Obteniendo ejecución",
    "mcp__n8n__delete_execution": "Eliminando ejecución",
}

_all_tools_cache: list[dict] | None = None


async def _get_all_tool_definitions() -> list[dict]:
    """Return native tools + discovered MCP tools merged."""
    global _all_tools_cache
    if _all_tools_cache is not None:
        return _all_tools_cache

    all_tools = list(TOOL_DEFINITIONS)

    try:
        manager = get_mcp_manager()
        await manager.discover_tools()
        mcp_defs = manager.get_openai_tool_definitions()
        if mcp_defs:
            all_tools.extend(mcp_defs)
            for tool in manager._discovered_tools:
                label = f"MCP: {tool.server_name}/{tool.tool_name}"
                TOOL_LABELS[f"mcp__{tool.server_name}__{tool.tool_name}"] = label
            logger.info(f"MCP: loaded {len(mcp_defs)} external tools")
    except Exception as e:
        logger.warning(f"MCP tool discovery failed: {e}")

    _all_tools_cache = all_tools
    return all_tools


async def _execute_tool_call(fn_name: str, fn_args: dict) -> str:
    """Route tool call to native executor or MCP client."""
    manager = get_mcp_manager()
    mcp_parsed = manager.parse_mcp_tool_call(fn_name)

    if mcp_parsed:
        server_name, tool_name = mcp_parsed
        logger.info(f"MCP tool call: {server_name}/{tool_name}")
        return await manager.call_tool(server_name, tool_name, fn_args)
    else:
        return execute_tool(fn_name, fn_args)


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

    all_tools = await _get_all_tool_definitions()

    for _round in range(MAX_TOOL_ROUNDS):
        response = await client.chat.completions.create(
            model=chat_model,
            temperature=0.2,
            messages=api_messages,
            tools=all_tools,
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

                result = await _execute_tool_call(fn_name, fn_args)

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
