import time
import uuid
from dataclasses import dataclass, field
from threading import Lock
from typing import Any

import pandas as pd
from sqlalchemy.engine import Engine

from core.config import get_settings

settings = get_settings()


@dataclass
class SessionData:
    created_at: float = field(default_factory=time.time)
    dataframe: pd.DataFrame | None = None
    profile: dict[str, Any] | None = None
    db_engine: Engine | None = None
    db_schema: dict[str, Any] | None = None

    def touch(self) -> None:
        self.created_at = time.time()


class SessionStore:
    """In-memory session cache keyed by session_id, with a fixed TTL.

    Holds the uploaded dataframe / connected DB engine and their profiles so
    downstream agents (Phase 3+) never need to re-read raw data or re-connect.
    """

    def __init__(self, ttl_seconds: int = settings.session_ttl_seconds):
        self._ttl = ttl_seconds
        self._store: dict[str, SessionData] = {}
        self._lock = Lock()

    def create(self) -> str:
        session_id = str(uuid.uuid4())
        with self._lock:
            self._store[session_id] = SessionData()
        return session_id

    def get(self, session_id: str) -> SessionData | None:
        self._evict_expired()
        with self._lock:
            data = self._store.get(session_id)
            if data:
                data.touch()
            return data

    def get_or_create(self, session_id: str | None) -> tuple[str, SessionData]:
        if session_id:
            data = self.get(session_id)
            if data:
                return session_id, data
        new_id = self.create()
        return new_id, self._store[new_id]

    def update(self, session_id: str, **fields: Any) -> None:
        with self._lock:
            data = self._store.get(session_id)
            if data is None:
                data = SessionData()
                self._store[session_id] = data
            for key, value in fields.items():
                setattr(data, key, value)
            data.touch()

    def _evict_expired(self) -> None:
        now = time.time()
        with self._lock:
            expired = [
                sid for sid, data in self._store.items() if now - data.created_at > self._ttl
            ]
            for sid in expired:
                del self._store[sid]


session_store = SessionStore()
