import psycopg2
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.config import get_settings
from app.schemas.rag import IngestResponse
from app.services.rag_service import ingest_document

router = APIRouter(tags=["rag"])


@router.post("/rag/ingest", response_model=IngestResponse)
async def ingest_endpoint(file: UploadFile = File(...)) -> IngestResponse:
    try:
        doc = await ingest_document(file)
        return IngestResponse(**doc)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/rag/documents")
async def clear_documents():
    try:
        settings = get_settings()
        conn = psycopg2.connect(settings.database_url_sync)
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM langchain_pg_embedding
                    WHERE collection_id = (
                        SELECT uuid FROM langchain_pg_collection WHERE name = 'documents'
                    )
                """)
            conn.commit()
        finally:
            conn.close()
        return {"status": "ok", "message": "All documents cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
