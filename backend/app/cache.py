"""SQLite cache for paid API responses.

Every Crustdata and Olostep call goes through here, so a repeated request (during
development, demos or eval runs) costs no credits. Keys are a hash of the provider
name plus the canonical JSON of the request.
"""

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS api_cache (
    key         TEXT PRIMARY KEY,
    provider    TEXT NOT NULL,
    request     TEXT NOT NULL,
    response    TEXT NOT NULL,
    meta        TEXT,
    created_at  REAL NOT NULL
)
"""


def cache_key(provider: str, request: Any) -> str:
    canonical = json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{provider}\n{canonical}".encode()).hexdigest()


class ApiCache:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        with self._connect() as conn:
            conn.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def get(self, provider: str, request: Any) -> tuple[Any, dict] | None:
        key = cache_key(provider, request)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT response, meta FROM api_cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        return json.loads(row[0]), json.loads(row[1] or "{}")

    def put(self, provider: str, request: Any, response: Any, meta: dict | None = None) -> None:
        key = cache_key(provider, request)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO api_cache VALUES (?, ?, ?, ?, ?, ?)",
                (
                    key,
                    provider,
                    json.dumps(request, ensure_ascii=False),
                    json.dumps(response, ensure_ascii=False),
                    json.dumps(meta or {}),
                    time.time(),
                ),
            )
