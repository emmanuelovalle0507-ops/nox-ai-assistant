"""Voice endpoints – Speech-to-Text (Whisper) and Text-to-Speech (OpenAI TTS)."""

from io import BytesIO

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.services.llm_service import get_openai_client

router = APIRouter(prefix="/voice", tags=["voice"])


# ── STT: Audio → Text (Whisper) ──────────────────────────────

@router.post("/stt")
async def speech_to_text(file: UploadFile = File(...)):
    """Transcribe audio to text using OpenAI Whisper."""
    allowed_types = [
        "audio/webm", "audio/mp4", "audio/mpeg", "audio/wav",
        "audio/ogg", "audio/flac", "audio/x-m4a", "video/webm",
    ]
    content_type = file.content_type or ""
    if not any(ct in content_type for ct in ["audio/", "video/"]):
        raise HTTPException(status_code=400, detail=f"Tipo de archivo no soportado: {content_type}")

    try:
        client = get_openai_client()
        audio_bytes = await file.read()

        transcript = await client.audio.transcriptions.create(
            model="whisper-1",
            file=("audio.webm", audio_bytes, content_type),
            response_format="text",
        )

        text = transcript.strip() if isinstance(transcript, str) else str(transcript)
        return {"text": text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error transcribiendo audio: {str(e)}")


# ── TTS: Text → Audio (OpenAI TTS) ──────────────────────────

class TTSRequest(BaseModel):
    text: str
    voice: str = "nova"  # alloy, echo, fable, onyx, nova, shimmer


@router.post("/tts")
async def text_to_speech(req: TTSRequest):
    """Convert text to speech using OpenAI TTS. Returns audio/mpeg stream."""
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="El texto no puede estar vacío")

    try:
        client = get_openai_client()
        response = await client.audio.speech.create(
            model="tts-1",
            voice=req.voice,
            input=req.text[:4096],  # TTS limit
            response_format="mp3",
        )

        audio_bytes = response.content
        return StreamingResponse(
            BytesIO(audio_bytes),
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": "inline; filename=nox-response.mp3",
                "Content-Length": str(len(audio_bytes)),
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generando audio: {str(e)}")
