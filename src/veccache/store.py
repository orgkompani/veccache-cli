"""SQLite-backed cache that maps normalized text to embedding vectors."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

DEFAULT_DB = "cache.db"
DEFAULT_MODEL = "default"

SCHEMA = """
CREATE TABLE IF NOT EXISTS vectors (
    key        TEXT PRIMARY KEY,
    text       TEXT NOT NULL,
    vector     TEXT NOT NULL,
    dim        INTEGER NOT NULL,
    model      TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL
);
CREATE INDEX IF NOT EXISTS vectors_model_idx ON vectors (model);
"""


def normalize(text: str) -> str:
    """Collapse runs of whitespace so cosmetic edits reuse the same entry."""
    return " ".join(text.split())


def content_hash(text: str, model: str = DEFAULT_MODEL) -> str:
    """Return a stable hex digest for a text and model pair."""
    payload = model + "\x00" + normalize(text)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class Cache:
    """A small key/value store for embedding responses."""

    def __init__(
        self,
        db_path: str | Path = DEFAULT_DB,
        model: str = DEFAULT_MODEL,
        ttl: float | None = None,
    ) -> None:
        self.path = Path(db_path)
        self.model = model
        self.ttl = ttl
        self._conn: sqlite3.Connection | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.path))
            self._conn.row_factory = sqlite3.Row
            self._conn.executescript(SCHEMA)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "Cache":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def get(self, text: str) -> dict[str, Any] | None:
        key = content_hash(text, self.model)
        row = self.conn.execute(
            "SELECT text, vector, dim, model, created_at, expires_at FROM vectors WHERE key = ?",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if row["expires_at"] is not None and row["expires_at"] <= time.time():
            self.conn.execute("DELETE FROM vectors WHERE key = ?", (key,))
            self.conn.commit()
            return None
        return {
            "key": key,
            "text": row["text"],
            "vector": json.loads(row["vector"]),
            "dim": row["dim"],
            "model": row["model"],
            "created_at": row["created_at"],
        }

    def put(self, text: str, vector: list[float]) -> str:
        if not vector:
            raise ValueError("vector must contain at least one value")
        key = content_hash(text, self.model)
        now = time.time()
        expires = now + self.ttl if self.ttl else None
        self.conn.execute(
            "INSERT OR REPLACE INTO vectors (key, text, vector, dim, model, created_at, expires_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (key, normalize(text), json.dumps(vector), len(vector), self.model, now, expires),
        )
        self.conn.commit()
        return key

    def delete(self, text: str) -> bool:
        cur = self.conn.execute(
            "DELETE FROM vectors WHERE key = ?", (content_hash(text, self.model),)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def purge(self) -> int:
        cur = self.conn.execute(
            "DELETE FROM vectors WHERE expires_at IS NOT NULL AND expires_at <= ?",
            (time.time(),),
        )
        self.conn.commit()
        return cur.rowcount

    def stats(self) -> dict[str, Any]:
        row = self.conn.execute(
            "SELECT COUNT(*) AS entries, COUNT(DISTINCT model) AS models,"
            " MAX(dim) AS max_dim FROM vectors"
        ).fetchone()
        return {
            "entries": row["entries"],
            "models": row["models"],
            "max_dim": row["max_dim"] or 0,
            "db": str(self.path),
        }
