from __future__ import annotations

import io

from fastapi import UploadFile
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from pypdf import PdfReader
from docx import Document as DocxDocument

from app.services.rag_store import get_vectorstore


async def ingest_document(file: UploadFile) -> dict:
    filename = file.filename or "uploaded"
    content_type = (file.content_type or "").lower()

    raw = await file.read()
    text = _extract_text(filename=filename, content_type=content_type, raw=raw)

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks = splitter.split_text(text)

    docs = [Document(page_content=c, metadata={"source": filename}) for c in chunks if c.strip()]

    if not docs:
        raise ValueError("No text could be extracted from the uploaded document")

    vs = get_vectorstore()
    vs.add_documents(docs)

    return {"filename": filename, "chunks_added": len(docs)}


def _extract_text(filename: str, content_type: str, raw: bytes) -> str:
    name_lower = filename.lower()
    is_pdf = name_lower.endswith(".pdf") or "pdf" in content_type
    is_docx = name_lower.endswith(".docx") or "wordprocessingml" in content_type
    is_txt = name_lower.endswith(".txt") or "text" in content_type or content_type == "application/octet-stream"

    if is_pdf:
        reader = PdfReader(io.BytesIO(raw))
        pages = []
        for p in reader.pages:
            pages.append(p.extract_text() or "")
        return "\n".join(pages)

    if is_docx:
        doc = DocxDocument(io.BytesIO(raw))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

    if is_txt:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("latin-1")

    raise ValueError("Unsupported file type. Please upload a PDF, DOCX, or TXT file.")
