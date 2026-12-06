"""SQLite persistence for pipeline runs, their event log, results and outreach drafts."""

import json
import secrets
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from app.models import OutreachRecord, RoleSpec, ScreenedCandidate

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, created_at REAL, status TEXT, brief TEXT, spec TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS run_events (
    run_id TEXT, seq INTEGER, ts REAL, type TEXT, data TEXT, PRIMARY KEY (run_id, seq)
);
CREATE TABLE IF NOT EXISTS results (
    run_id TEXT, candidate_id TEXT, score REAL, data TEXT, PRIMARY KEY (run_id, candidate_id)
);
CREATE TABLE IF NOT EXISTS outreach (
    id TEXT PRIMARY KEY, run_id TEXT, candidate_id TEXT, status TEXT, data TEXT, updated_at REAL
);
CREATE TABLE IF NOT EXISTS shares (
    token TEXT PRIMARY KEY, run_id TEXT UNIQUE, created_at REAL
);
"""


class Store:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._lock = threading.Lock()  # pipeline workers write from several threads
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    # ---------------------------------------------------------------- runs
    def create_run(self, brief: str | None, spec: RoleSpec | None) -> str:
        run_id = uuid.uuid4().hex[:12]
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?)",
                (run_id, time.time(), "queued", brief, spec.model_dump_json() if spec else None, None),
            )
        return run_id

    def update_run(self, run_id: str, *, status: str | None = None, spec: RoleSpec | None = None,
                   error: str | None = None) -> None:
        sets, args = [], []
        if status is not None:
            sets.append("status = ?"); args.append(status)
        if spec is not None:
            sets.append("spec = ?"); args.append(spec.model_dump_json())
        if error is not None:
            sets.append("error = ?"); args.append(error)
        if not sets:
            return
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE runs SET {', '.join(sets)} WHERE id = ?", (*args, run_id))

    def get_run(self, run_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        run = dict(row)
        run["spec"] = json.loads(run["spec"]) if run["spec"] else None
        return run

    def list_runs(self, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, status, brief FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_run(self, run_id: str) -> bool:
        """Delete a run and everything that belongs to it (events, results, outreach, share links)."""
        with self._connect() as conn:
            for table in ("run_events", "results", "outreach", "shares"):
                conn.execute(f"DELETE FROM {table} WHERE run_id = ?", (run_id,))
            return conn.execute("DELETE FROM runs WHERE id = ?", (run_id,)).rowcount > 0

    # ---------------------------------------------------------------- events
    def add_event(self, run_id: str, type_: str, data: dict | None = None) -> None:
        with self._lock, self._connect() as conn:
            seq = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM run_events WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO run_events VALUES (?, ?, ?, ?, ?)",
                (run_id, seq, time.time(), type_, json.dumps(data or {}, ensure_ascii=False)),
            )

    def events_after(self, run_id: str, seq: int = 0) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT seq, ts, type, data FROM run_events WHERE run_id = ? AND seq > ? ORDER BY seq",
                (run_id, seq),
            ).fetchall()
        return [{**dict(r), "data": json.loads(r["data"])} for r in rows]

    # ---------------------------------------------------------------- results
    def save_result(self, run_id: str, sc: ScreenedCandidate) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO results VALUES (?, ?, ?, ?)",
                (run_id, sc.candidate.source_id, sc.score, sc.model_dump_json()),
            )

    def results(self, run_id: str) -> list[ScreenedCandidate]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT data FROM results WHERE run_id = ? ORDER BY score DESC", (run_id,)
            ).fetchall()
        return [ScreenedCandidate.model_validate_json(r["data"]) for r in rows]

    # ---------------------------------------------------------------- outreach
    def save_outreach(self, rec: OutreachRecord) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO outreach VALUES (?, ?, ?, ?, ?, ?)",
                (rec.id, rec.run_id, rec.candidate_id, rec.status, rec.model_dump_json(), time.time()),
            )

    def get_outreach(self, outreach_id: str) -> OutreachRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT data FROM outreach WHERE id = ?", (outreach_id,)).fetchone()
        return OutreachRecord.model_validate_json(row["data"]) if row else None

    # ---------------------------------------------------------------- share links
    def share_token(self, run_id: str) -> str:
        """Return the run's read-only share token, creating an unguessable one if needed."""
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT token FROM shares WHERE run_id = ?", (run_id,)).fetchone()
            if row:
                return row["token"]
            token = secrets.token_urlsafe(18)
            conn.execute("INSERT INTO shares VALUES (?, ?, ?)", (token, run_id, time.time()))
            return token

    def run_for_token(self, token: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT run_id FROM shares WHERE token = ?", (token,)).fetchone()
        return row["run_id"] if row else None

    def outreach_for_run(self, run_id: str) -> list[OutreachRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT data FROM outreach WHERE run_id = ? ORDER BY updated_at", (run_id,)
            ).fetchall()
        return [OutreachRecord.model_validate_json(r["data"]) for r in rows]
