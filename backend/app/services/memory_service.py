from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, TypedDict


class Message(TypedDict):
    role: str
    content: str


@dataclass
class SessionMemory:
    messages: List[Message]


_sessions: Dict[str, SessionMemory] = {}


def get_session(session_id: str) -> SessionMemory:
    if session_id not in _sessions:
        _sessions[session_id] = SessionMemory(messages=[])
    return _sessions[session_id]


def append_message(session_id: str, role: str, content: str) -> None:
    session = get_session(session_id)
    session.messages.append({"role": role, "content": content})


def get_messages(session_id: str) -> List[Message]:
    return list(get_session(session_id).messages)
