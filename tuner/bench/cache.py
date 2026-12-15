"""SQLite cache of transcriptions, keyed by (system name, SHA-256 of the audio file).

A hit is only used when the stored system version matches, so changing a model's
options re-runs it. The cache holds transcripts: keep it under data/ (gitignored).
"""

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from tuner.adapters.base import Transcription

SCHEMA = """
CREATE TABLE IF NOT EXISTS results (
    system TEXT NOT NULL,
    audio_sha256 TEXT NOT NULL,
    version TEXT NOT NULL,
    text TEXT NOT NULL,
    latency_s REAL NOT NULL,
    cost_usd REAL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (system, audio_sha256)
)
"""


def audio_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cache_key(audio_hash: str, condition: str = "clean") -> str:
    """The cache's audio key: the file hash, plus the condition when the audio was altered.

    Clean keys are the bare hash, so caches written before conditions existed still hit.
    """
    return audio_hash if condition == "clean" else f"{audio_hash}:{condition}"


class ResultCache:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._connect() as db:
            db.execute(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """A connection that commits on success and is always closed (Windows locks files)."""
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, system: str, audio_hash: str, version: str) -> Transcription | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT text, latency_s, cost_usd, version FROM results "
                "WHERE system = ? AND audio_sha256 = ?",
                (system, audio_hash),
            ).fetchone()
        if row is None or row[3] != version:
            return None
        return Transcription(text=row[0], latency_s=row[1], cost_usd=row[2])

    def put(self, system: str, audio_hash: str, version: str, result: Transcription) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO results VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    system,
                    audio_hash,
                    version,
                    result.text,
                    result.latency_s,
                    result.cost_usd,
                    datetime.now(UTC).isoformat(timespec="seconds"),
                ),
            )
