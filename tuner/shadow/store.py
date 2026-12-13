"""SQLite log of shadow requests: both transcripts, latencies, agreement and a word diff.

The log holds transcripts of live audio. Keep it under data/ (gitignored), never commit it.
"""

import difflib
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from tuner.normalize import normalize_tokens
from tuner.score import word_counts

DEFAULT_DB = Path("data/shadow/shadow.sqlite")

SCHEMA = """
CREATE TABLE IF NOT EXISTS shadow (
    request_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    audio_sha256 TEXT NOT NULL,
    audio_seconds REAL,
    primary_system TEXT NOT NULL,
    primary_text TEXT NOT NULL,
    primary_latency_s REAL NOT NULL,
    candidate_system TEXT NOT NULL,
    candidate_text TEXT,
    candidate_latency_s REAL,
    candidate_error TEXT,
    agree INTEGER,
    word_errors INTEGER,
    word_count INTEGER,
    diff TEXT
)
"""


@dataclass(frozen=True)
class Comparison:
    agree: bool  # same words after normalization
    word_errors: int  # edits to turn the primary's words into the candidate's
    word_count: int  # normalized words in the primary transcript
    diff: str


def word_diff(a: list[str], b: list[str]) -> str:
    """Compact diff: [-removed-] {+added+}, unchanged words kept."""
    out: list[str] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            out += a[i1:i2]
            continue
        if i2 > i1:
            out.append("[-" + " ".join(a[i1:i2]) + "-]")
        if j2 > j1:
            out.append("{+" + " ".join(b[j1:j2]) + "+}")
    return " ".join(out)


def compare(primary: str, candidate: str) -> Comparison:
    """Compare two transcripts after the Indian normalizer. No reference is involved."""
    a, b = normalize_tokens(primary), normalize_tokens(candidate)
    counts = word_counts(" ".join(a), " ".join(b))
    return Comparison(a == b, counts.errors, len(a), word_diff(a, b))


@dataclass(frozen=True)
class ShadowRecord:
    request_id: str
    audio_sha256: str
    audio_seconds: float | None
    primary_system: str
    primary_text: str
    primary_latency_s: float
    candidate_system: str
    candidate_text: str | None
    candidate_latency_s: float | None
    candidate_error: str | None


class ShadowStore:
    def __init__(self, path: Path = DEFAULT_DB) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._connect() as db:
            db.execute(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, record: ShadowRecord) -> None:
        cmp = (
            compare(record.primary_text, record.candidate_text)
            if record.candidate_text is not None
            else None
        )
        with self._connect() as db:
            db.execute(
                "INSERT INTO shadow VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    record.request_id,
                    datetime.now(UTC).isoformat(timespec="milliseconds"),
                    record.audio_sha256,
                    record.audio_seconds,
                    record.primary_system,
                    record.primary_text,
                    record.primary_latency_s,
                    record.candidate_system,
                    record.candidate_text,
                    record.candidate_latency_s,
                    record.candidate_error,
                    None if cmp is None else int(cmp.agree),
                    None if cmp is None else cmp.word_errors,
                    None if cmp is None else cmp.word_count,
                    None if cmp is None else cmp.diff,
                ),
            )

    def rows(self) -> list[dict[str, object]]:
        with self._connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM shadow ORDER BY created_at")]
