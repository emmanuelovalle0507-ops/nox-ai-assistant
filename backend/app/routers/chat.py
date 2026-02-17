import json
import logging
import traceback
from collections.abc import AsyncGenerator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import chat, chat_stream

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest) -> ChatResponse:
    try:
        result = await chat(
            message=payload.message,
            session_id=payload.session_id,
            model=payload.model,
        )
        return ChatResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


async def _safe_stream(payload: ChatRequest) -> AsyncGenerator[str, None]:
    try:
        async for chunk in chat_stream(
            message=payload.message,
            session_id=payload.session_id,
            model=payload.model,
        ):
            yield chunk
    except Exception as e:
        logger.error(f"Stream error: {e}\n{traceback.format_exc()}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"


@router.post("/chat/stream")
async def chat_stream_endpoint(payload: ChatRequest):
    return StreamingResponse(
        _safe_stream(payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
