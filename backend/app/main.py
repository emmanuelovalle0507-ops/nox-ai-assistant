from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import chat, conversations, mcp, rag, voice


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(title="Nox AI Assistant API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(chat.router, prefix="/api")
    app.include_router(rag.router, prefix="/api")
    app.include_router(mcp.router, prefix="/api")
    app.include_router(conversations.router, prefix="/api")
    app.include_router(voice.router, prefix="/api")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
