from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str = Field(min_length=1)
    model: str | None = Field(default=None, description="Override chat model (e.g. gpt-4o, gpt-3.5-turbo)")


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[dict] = []
