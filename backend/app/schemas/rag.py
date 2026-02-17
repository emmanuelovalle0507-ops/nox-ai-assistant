from pydantic import BaseModel


class IngestResponse(BaseModel):
    filename: str
    chunks_added: int
