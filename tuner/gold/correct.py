"""Read a gold set for correction and save one corrected utterance at a time.

Every save re-reads gold.jsonl, replaces only that utterance's line and swaps the whole
file in atomically, so a crash never leaves it half written and edits made elsewhere to
other lines survive.
"""

import json
import os
import threading
import time
import unicodedata
import uuid
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from tuner.bench.cache import ResultCache, audio_sha256, cache_key
from tuner.gold.schema import (
    GOLD_NAME,
    AudioQuality,
    Entity,
    GoldUtterance,
    LanguageMix,
)
from tuner.jsonl import read_jsonl

REPLACE_TRIES = 6


class StaleTextError(ValueError):
    """The clip in the file is no longer what the editor started from."""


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


def _in_word(char: str) -> bool:
    # Marks and joiners count: a matra or virama is part of the Devanagari word it follows.
    return unicodedata.category(char)[0] in "LMN" or char in "\u200c\u200d"


def occurrences(span: str, text: str) -> int:
    """How often span appears in text as whole words: "40000" is not in "400001"."""
    count, start = 0, text.find(span) if span else -1
    while start >= 0:
        end = start + len(span)
        cut_before = start > 0 and _in_word(text[start - 1]) and _in_word(span[0])
        cut_after = end < len(text) and _in_word(text[end]) and _in_word(span[-1])
        whole = not cut_before and not cut_after
        count += whole
        start = text.find(span, end if whole else start + 1)
    return count


def check_entities(
    entities: Sequence[Entity], text: str, *, drop_lost: bool = False
) -> list[Entity]:
    """The entities, tidied, once each one is known to match words in text.

    Raises LostEntitiesError for entities not in the text (or leaves them out with
    drop_lost), and ValueError when one span is tagged more often than it is said.
    """
    tidy = [
        Entity(
            type=e.type, text=clean_text(e.text) or e.text, value=(e.value or "").strip() or None
        )
        for e in entities
    ]
    lost = [e.text for e in tidy if not occurrences(e.text, text)]
    if lost and not drop_lost:
        raise LostEntitiesError(lost)
    kept = [e for e in tidy if occurrences(e.text, text)]
    for span, tagged in Counter(e.text for e in kept).items():
        said = occurrences(span, text)
        if tagged > said:
            raise ValueError(f'"{span}" has {tagged} tags but is in the text {said}x')
    return kept


def corrected(
    utterance: GoldUtterance,
    text: str,
    now: datetime,
    *,
    entities: Sequence[Entity] | None = None,
    drop_entities: bool = False,
    language_mix: LanguageMix | None = None,
    audio_quality: AudioQuality | None = None,
) -> GoldUtterance:
    """The utterance with its new text, entities, language and audio quality (None keeps
    the ones it has), marked corrected. The first text is kept for good."""
    text = clean_text(text)
    if not text:
        raise ValueError("the reference text is empty")
    if entities is None:
        entities = utterance.tags.entities
    kept = check_entities(entities, text, drop_lost=drop_entities)
    data = utterance.model_dump()
    data["tags"]["entities"] = [e.model_dump() for e in kept]
    if language_mix is not None:
        data["tags"]["language_mix"] = language_mix
    if audio_quality is not None:
        data["tags"]["audio_quality"] = audio_quality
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
        self,
        clip_id: str,
        text: str,
        *,
        base_text: str,
        entities: Sequence[Entity] | None = None,
        base_entities: Sequence[Entity] | None = None,
        drop_entities: bool = False,
        language_mix: LanguageMix | None = None,
        base_language_mix: LanguageMix | None = None,
        audio_quality: AudioQuality | None = None,
        base_audio_quality: AudioQuality | None = None,
    ) -> GoldUtterance:
        """Save new text, and new entities, language and audio quality if given, for one clip.

        The base_ arguments are what the editor started from.
        """
        with self._lock:
            current = next((u for u in self._read() if u.id == clip_id), None)
            if current is None:
                raise KeyError(clip_id)
            tags = current.tags
            if (
                current.reference_text != base_text
                or (base_entities is not None and tags.entities != list(base_entities))
                or (base_language_mix is not None and tags.language_mix != base_language_mix)
                or (base_audio_quality is not None and tags.audio_quality != base_audio_quality)
            ):
                raise StaleTextError("this clip was changed elsewhere; reload the page")
            updated = corrected(
                current,
                text,
                datetime.now(UTC),
                entities=entities,
                drop_entities=drop_entities,
                language_mix=language_mix,
                audio_quality=audio_quality,
            )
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
