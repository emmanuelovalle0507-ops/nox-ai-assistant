# Nox — AI Personal Assistant

A full-stack AI personal assistant with tools, memory, RAG, and web search.

## Tech Stack

- **Backend**: FastAPI + Python 3.10+ + OpenAI GPT-4o
- **Frontend**: Next.js 14 (App Router) + TypeScript + Tailwind CSS
- **Database**: Supabase PostgreSQL + pgvector
- **AI Tools**: Web search, knowledge base (RAG), long-term memory, conversation history

## Features

- Streaming chat with SSE (Server-Sent Events)
- Tool status indicators (shows what Nox is doing: searching, reading memory, etc.)
- LLM-generated conversation titles
- Document ingestion (PDF/TXT) with vector search
- Long-term user memory (saves and recalls personal info)
- Web search via DuckDuckGo
- Conversation history with sidebar
- Mobile responsive design
- Dark/light theme
- Voice input support
- Markdown rendering with syntax highlighting

## Project Structure

```
backend/
  app/
    main.py              # FastAPI entrypoint
    core/config.py       # Settings & env vars
    routers/             # API routes (chat, conversations, rag)
    services/            # Business logic (chat, database, tools, RAG, memory)
  requirements.txt
  .env.example
frontend/
  app/                   # Next.js App Router
  components/            # ChatShell, ChatPanel, UploadSidebar
  hooks/                 # useChat, useVoice, useTheme
  lib/                   # API client
```

## Setup

### 1. Backend

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows
pip install -r requirements.txt
```

Copy `.env.example` → `.env` and fill in:
- `OPENAI_API_KEY` — your OpenAI API key
- `SUPABASE_DB_HOST` — Supabase pooler host (IPv4)
- `SUPABASE_DB_PASSWORD` — your database password
- `SUPABASE_DB_USER` — e.g. `postgres.your-project-ref`

Run:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend

```bash
cd frontend
npm install
```

Create `.env.local`:
```
NEXT_PUBLIC_API_BASE=http://localhost:8000
```

Run:

```bash
npm run dev
```

Open **http://localhost:3000**

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat/stream` | Streaming chat (SSE) |
| POST | `/api/chat` | Non-streaming chat |
| GET | `/api/conversations` | List conversations |
| GET | `/api/conversations/{id}` | Get conversation detail |
| DELETE | `/api/conversations/{id}` | Delete conversation |
| POST | `/api/rag/ingest` | Upload document (PDF/TXT) |
| GET | `/api/rag/documents` | List ingested documents |

## Environment Variables

See `backend/.env.example` for all available configuration options.
