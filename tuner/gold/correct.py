"""Read a gold set for correction and save one corrected utterance at a time.

Every save re-reads gold.jsonl, replaces only that utterance's line and swaps the whole
file in atomically, so a crash never leaves it half written and edits made elsewhere to
other lines survive.
"""

import json
import os
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from tuner.bench.cache import ResultCache, audio_sha256, cache_key
from tuner.gold.schema import GOLD_NAME, GoldUtterance
from tuner.jsonl import read_jsonl

REPLACE_TRIES = 6


class StaleTextError(ValueError):
    """The clip's text in the file is no longer what the editor started from."""


class LostEntitiesError(ValueError):
    """The new text no longer contains some tagged entities."""

    def __init__(self, entities: list[str]) -> None:
        super().__init__(f"tagged entities not in the new text: {', '.join(entities)}")
        self.entities = entities


def atomic_write(path: Path, data: bytes) -> None:
    """Write data to a temp file next to path, then rename it over path."""
    path = path.resolve()  # replace a symlink's target, not the link
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with tmp.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(1, REPLACE_TRIES + 1):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                # Windows: a sync client or virus scanner can hold the file for a moment.
                if attempt == REPLACE_TRIES:
                    raise
                time.sleep(0.05 * attempt)
    finally:
        tmp.unlink(missing_ok=True)


def clean_text(text: str) -> str:
    """One line, no outer spaces. Script, spelling and inner spacing stay as typed."""
    return " ".join(line.strip() for line in text.splitlines() if line.strip())


def corrected(
    utterance: GoldUtterance, text: str, now: datetime, *, drop_entities: bool = False
) -> GoldUtterance:
    """The utterance with its new text, marked corrected. The first text is kept for good."""
    text = clean_text(text)
    if not text:
        raise ValueError("the reference text is empty")
    lost = [e.text for e in utterance.tags.entities if e.text not in text]
    if lost and not drop_entities:
        raise LostEntitiesError(lost)
    data = utterance.model_dump()
    data["tags"]["entities"] = [e for e in data["tags"]["entities"] if e["text"] in text]
    original = utterance.original_text
    data |= {
        "reference_text": text,
        "status": "corrected",
        "original_text": utterance.reference_text if original is None else original,
        "corrected_at": now.astimezone(UTC).replace(microsecond=0),
    }
    return GoldUtterance.model_validate(data)


class GoldStore:
    def __init__(self, path: Path) -> None:
        """path is gold.jsonl, or the folder that holds it."""
        self.path = path / GOLD_NAME if path.is_dir() else path
        if not self.path.is_file():
            raise FileNotFoundError(f"{self.path} not found; run `tuner gold init` first")
        self._lock = threading.Lock()

    def load(self) -> list[GoldUtterance]:
        with self._lock:  # on Windows an open reader would block a save's rename
            return self._read()

    def _read(self) -> list[GoldUtterance]:
        utterances = read_jsonl(self.path, GoldUtterance)
        seen: set[str] = set()
        for u in utterances:
            if u.id in seen:
                raise ValueError(f"{self.path}: id {u.id!r} appears more than once")
            seen.add(u.id)
        return utterances

    def audio_path(self, utterance: GoldUtterance) -> Path:
        return self.path.parent / utterance.audio_path

    def save(
        self, clip_id: str, text: str, *, base_text: str, drop_entities: bool = False
    ) -> GoldUtterance:
        """Save new text for one clip. base_text is the text the editor started from."""
        with self._lock:
            current = next((u for u in self._read() if u.id == clip_id), None)
            if current is None:
                raise KeyError(clip_id)
            if current.reference_text != base_text:
                raise StaleTextError("this clip was changed elsewhere; reload the page")
            updated = corrected(current, text, datetime.now(UTC), drop_entities=drop_entities)
            lines = self.path.read_bytes().splitlines(keepends=True)
            for i, line in enumerate(lines):
                if line.strip() and json.loads(line)["id"] == clip_id:
                    ending = line[len(line.rstrip(b"\r\n")) :]
                    lines[i] = updated.model_dump_json().encode("utf-8") + ending
            atomic_write(self.path, b"".join(lines))
            return updated


def load_hypotheses(
    run_dir: Path,
    system: str,
    clips: list[GoldUtterance],
    audio_path: Callable[[GoldUtterance], Path],
    cache_path: Path,
) -> dict[str, str]:
    """One system's output per clip id: from the transcription cache, else worst.json.

    A run folder holds text only for each system's worst examples, so clips found in
    neither place are left out.
    """
    meta = json.loads((run_dir / "run.json").read_text("utf-8"))
    versions = {s["name"]: s["version"] for s in meta["systems"]}
    if system not in versions:
        raise ValueError(f"{system} is not in {run_dir}; choose from {', '.join(versions)}")
    worst_path = run_dir / "worst.json"
    worst = json.loads(worst_path.read_text("utf-8")) if worst_path.is_file() else {}
    by_id = {row["id"]: row["hypothesis"] for row in worst.get(system, [])}
    texts = {c.id: by_id[c.id] for c in clips if c.id in by_id}
    if cache_path.is_file():
        cache = ResultCache(cache_path)
        for clip in clips:
            audio = audio_path(clip)
            if not audio.is_file():
                continue
            key = cache_key(audio_sha256(audio), meta.get("condition", "clean"))
            hit = cache.get(system, key, versions[system])
            if hit is not None:
                texts[clip.id] = hit.text
    return texts
