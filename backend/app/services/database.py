from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg2
import psycopg2.extras
import psycopg2.pool
from langchain_core.documents import Document

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_pool: psycopg2.pool.ThreadedConnectionPool | None = None
_tables_created = False


def _get_pool() -> psycopg2.pool.ThreadedConnectionPool:
    global _pool
    if _pool is None or _pool.closed:
        settings = get_settings()
        _pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=5,
            dsn=settings.database_url_sync,
        )
        _ensure_tables()
    return _pool


def _ensure_tables() -> None:
    global _tables_created
    if _tables_created:
        return
    pool = _get_pool()
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT 'Nueva conversación',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id SERIAL PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES conversations(session_id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id)
            """)
        conn.commit()
        _tables_created = True
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


@contextmanager
def _get_conn():
    pool = _get_pool()
    conn = pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


def ensure_conversation(session_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO conversations (session_id, title, created_at, updated_at) VALUES (%s, %s, %s, %s) ON CONFLICT (session_id) DO NOTHING",
                (session_id, "Nueva conversación", now, now),
            )


def save_message(session_id: str, role: str, content: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    ensure_conversation(session_id)
    with _get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO messages (session_id, role, content, created_at) VALUES (%s, %s, %s, %s)",
                (session_id, role, content, now),
            )
            cur.execute(
                "UPDATE conversations SET updated_at = %s WHERE session_id = %s",
                (now, session_id),
            )

    _save_message_to_vectorstore(session_id, role, content, now)


def _save_message_to_vectorstore(session_id: str, role: str, content: str, created_at: str) -> None:
    try:
        from app.services.rag_store import get_conversation_store

        store = get_conversation_store()
        doc = Document(
            page_content=content,
            metadata={
                "session_id": session_id,
                "role": role,
                "created_at": created_at,
            },
        )
        store.add_documents([doc])
    except Exception as e:
        logger.warning(f"Failed to save message to conversation vectorstore: {e}")


def update_title(session_id: str, title: str) -> None:
    with _get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE conversations SET title = %s WHERE session_id = %s",
                (title[:100], session_id),
            )


def list_conversations() -> list[dict]:
    with _get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT session_id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC LIMIT 50"
            )
            return [dict(r) for r in cur.fetchall()]


def get_conversation(session_id: str) -> dict | None:
    with _get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT session_id, title, created_at, updated_at FROM conversations WHERE session_id = %s",
                (session_id,),
            )
            conv = cur.fetchone()
            if not conv:
                return None

            cur.execute(
                "SELECT role, content, created_at FROM messages WHERE session_id = %s ORDER BY id ASC",
                (session_id,),
            )
            msgs = cur.fetchall()

    return {
        **dict(conv),
        "messages": [dict(m) for m in msgs],
    }


def get_full_history(limit: int = 50, offset: int = 0) -> list[dict]:
    with _get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT session_id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC LIMIT %s OFFSET %s",
                (limit, offset),
            )
            convs = cur.fetchall()

            result = []
            for conv in convs:
                cur.execute(
                    "SELECT role, content, created_at FROM messages WHERE session_id = %s ORDER BY id ASC",
                    (conv["session_id"],),
                )
                msgs = cur.fetchall()
                result.append({
                    **dict(conv),
                    "messages": [dict(m) for m in msgs],
                })
    return result


def delete_conversation(session_id: str) -> None:
    with _get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM messages WHERE session_id = %s", (session_id,))
            cur.execute("DELETE FROM conversations WHERE session_id = %s", (session_id,))

    _delete_conversation_vectors(session_id)


def _delete_conversation_vectors(session_id: str) -> None:
    try:
        settings = get_settings()
        conn2 = psycopg2.connect(settings.database_url_sync)
        try:
            with conn2.cursor() as cur:
                cur.execute("""
                    DELETE FROM langchain_pg_embedding
                    WHERE collection_id = (
                        SELECT uuid FROM langchain_pg_collection WHERE name = 'conversations'
                    )
                    AND cmetadata->>'session_id' = %s
                """, (session_id,))
            conn2.commit()
        finally:
            conn2.close()
    except Exception:
        pass
