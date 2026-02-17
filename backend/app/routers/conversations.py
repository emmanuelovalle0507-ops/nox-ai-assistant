from fastapi import APIRouter, HTTPException, Query

from app.services.database import list_conversations, get_conversation, delete_conversation, get_full_history

router = APIRouter(tags=["conversations"])


@router.get("/conversations")
async def get_all_conversations():
    return list_conversations()


@router.get("/conversations/history")
async def get_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return get_full_history(limit=limit, offset=offset)


@router.get("/conversations/{session_id}")
async def get_single_conversation(session_id: str):
    conv = get_conversation(session_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.delete("/conversations/{session_id}")
async def remove_conversation(session_id: str):
    delete_conversation(session_id)
    return {"status": "ok"}
