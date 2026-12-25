"""Import your own recordings of a numbered script as draft gold utterances.

The script is Markdown with one numbered sentence per line and its entities in brackets:

    4. Paanch lakh ka order hai. [amount: 500000]

The recording for line 4 is a file named 4 or 04 (.wav or .m4a). A bracket gives the
entity's value; the tag's `text` is found in the sentence, and a value that can't be found
exactly once is reported, never guessed.
"""

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soxr

from tuner.gold.correct import atomic_write
from tuner.gold.schema import GOLD_NAME, Entity, EntityType, GoldUtterance, LanguageMix, Tags
from tuner.ingest.audio import TARGET_SR, load_audio, write_wav
from tuner.ingest.vad import FRAME_S, frame_db
from tuner.jsonl import read_jsonl
from tuner.normalize import normalize_tokens

RECORDING_EXTENSIONS = frozenset({".wav", ".m4a"})
CLIPPED_LEVEL = 0.999
EDGE_S = 0.1  # less quiet than this before or after speech looks cut off
MUTED_DBFS = -80.0  # no real room is this quiet: the recorder silenced the pauses
SPEECH_RANGE_DB = 30.0  # quieter than this below the speech level is not speech

LINE_RE = re.compile(r"^\s*(\d+)\.\s+(.+?)\s*\[([^\[\]]*)\]\s*$")
TAG_SPLIT_RE = re.compile(rf",\s*(?=(?:{'|'.join(EntityType)})\s*:)")
FILE_NUMBER_RE = re.compile(r"\d+")
DIGIT_VALUE_TYPES = frozenset({EntityType.amount, EntityType.phone, EntityType.pin})


@dataclass(frozen=True)
class ScriptLine:
    number: int
    text: str
    tags: tuple[tuple[EntityType, str], ...]


@dataclass(frozen=True)
class AudioReport:
    seconds: float
    source_rate: int
    channels: int
    loudness_dbfs: float  # RMS of the whole clip
    speech_dbfs: float  # 90th percentile 30 ms frame
    noise_dbfs: float  # 10th percentile 30 ms frame
    peak_dbfs: float
    clipped_samples: int
    lead_s: float  # quiet before the first speech
    tail_s: float  # quiet after the last speech

    @property
    def snr_db(self) -> float:
        return self.speech_dbfs - self.noise_dbfs

    @property
    def start_cut(self) -> bool:
        return self.lead_s < EDGE_S

    @property
    def end_cut(self) -> bool:
        return self.tail_s < EDGE_S

    def line(self) -> str:
        edges = " ".join(
            f"{name} {'CUT OFF?' if cut else 'ok'} ({quiet:.2f} s quiet)"
            for name, cut, quiet in (
                ("start", self.start_cut, self.lead_s),
                ("end", self.end_cut, self.tail_s),
            )
        )
        if self.noise_dbfs <= MUTED_DBFS:
            noise = "noise not measurable (pauses are near digital silence)"
        else:
            noise = f"noise {self.noise_dbfs:.1f} dBFS (SNR {self.snr_db:.0f} dB)"
        return (
            f"{self.seconds:.2f} s, {self.source_rate} Hz x{self.channels}, "
            f"loudness {self.loudness_dbfs:.1f} dBFS (speech {self.speech_dbfs:.1f}), "
            f"peak {self.peak_dbfs:.1f} dBFS, {self.clipped_samples} clipped samples, "
            f"{noise}, {edges}"
        )


@dataclass
class ImportSummary:
    gold_path: Path
    added: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)  # already in the set, left as they are
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (file, reason)
    unmatched: list[str] = field(default_factory=list)
    reports: dict[str, AudioReport] = field(default_factory=dict)


def parse_script(path: Path) -> dict[int, ScriptLine]:
    """The numbered lines of the script. Raises ValueError on a line it can't read."""
    lines: dict[int, ScriptLine] = {}
    for row_no, row in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not re.match(r"\s*\d+\.\s", row):
            continue
        match = LINE_RE.match(row)
        if match is None:
            raise ValueError(f"{path.name}:{row_no}: a numbered line needs [type: value] tags")
        number = int(match.group(1))
        if number in lines:
            raise ValueError(f"{path.name}:{row_no}: line {number} appears twice")
        tags = []
        for part in TAG_SPLIT_RE.split(match.group(3)):
            kind, _, value = part.partition(":")
            if kind.strip() not in set(EntityType) or not value.strip():
                raise ValueError(f"{path.name}:{row_no}: can't read tag {part!r}")
            tags.append((EntityType(kind.strip()), value.strip()))
        lines[number] = ScriptLine(number, match.group(2), tuple(tags))
    if not lines:
        raise ValueError(f"{path}: no numbered script lines found")
    return lines


def _word_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each word, without the punctuation around it."""
    spans = []
    for match in re.finditer(r"\S+", text):
        start, end = match.span()
        while start < end and unicodedata.category(text[start])[0] == "P":
            start += 1
        while end > start and unicodedata.category(text[end - 1])[0] == "P":
            end -= 1
        if start < end:
            spans.append((start, end))
    return spans


def _key(text: str) -> str:
    return "".join(normalize_tokens(text))


def find_span(text: str, kind: EntityType, value: str) -> str | None:
    """The words of text that a tag's value stands for, or None if not exactly one place.

    First the value as written (ignoring case). Else, except for names, the words that
    normalize to the same thing: "paanch lakh" for 500000, "ABC 12345" for ABC12345.
    """
    words = _word_spans(text)
    runs = [(i, j) for i in range(len(words)) for j in range(i, len(words))]

    def phrase(run: tuple[int, int]) -> str:
        return text[words[run[0]][0] : words[run[1]][1]]

    found = [r for r in runs if phrase(r).casefold() == value.casefold()]
    if not found and kind is not EntityType.name:
        target = _key(value)
        same = [
            (i, j)
            for i, j in runs
            # An edge word the normalizer drops ("rupaye", "umm") is not part of the entity.
            if target
            and _key(phrase((i, i)))
            and _key(phrase((j, j)))
            and _key(phrase((i, j))) == target
        ]
        # "ek lakh" and "lakh" are both 100000: keep the longest of overlapping runs.
        found = [
            (i, j)
            for i, j in same
            if not any((a, b) != (i, j) and a <= i and j <= b for a, b in same)
        ]
    return phrase(found[0]) if len(found) == 1 else None


def script_entities(line: ScriptLine) -> tuple[list[Entity], list[str]]:
    """The line's entities, and a message for each tag that could not be placed."""
    entities, unmatched = [], []
    for kind, value in line.tags:
        span = find_span(line.text, kind, value)
        if span is None:
            unmatched.append(f"line {line.number}: [{kind}: {value}] not found in {line.text!r}")
            continue
        keep_value = kind in DIGIT_VALUE_TYPES or span.casefold() != value.casefold()
        entities.append(Entity(type=kind, text=span, value=value if keep_value else None))
    return entities, unmatched


def _decode_m4a(path: Path) -> tuple[np.ndarray, int]:
    """(channels, samples) float32 and the sample rate, through PyAV."""
    try:
        import av
    except ImportError as e:
        raise ImportError('reading .m4a needs PyAV: pip install "tuner-asr[whisper]"') from e
    with av.open(str(path)) as container:
        stream = container.streams.audio[0]
        to_float = av.AudioResampler(format="fltp")
        frames = [out for frame in container.decode(stream) for out in to_float.resample(frame)]
    if not frames:
        raise ValueError("no audio in the file")
    return np.concatenate([f.to_ndarray() for f in frames], axis=1), frames[0].sample_rate


def read_recording(path: Path) -> tuple[np.ndarray, np.ndarray, int]:
    """(source samples as channels x n, 16 kHz mono samples, source rate)."""
    if path.suffix.lower() == ".m4a":
        source, rate = _decode_m4a(path)
        mono = source.mean(axis=0)
        if rate != TARGET_SR:
            mono = soxr.resample(mono, rate, TARGET_SR)
        return source, np.ascontiguousarray(mono, dtype=np.float32), rate
    import soundfile as sf

    data, rate = sf.read(path, dtype="float32", always_2d=True)
    mono, _ = load_audio(path)
    return data.T, mono, int(rate)


def _dbfs(level: float) -> float:
    return float(20 * np.log10(max(level, 1e-5)))


def measure(source: np.ndarray, mono: np.ndarray, rate: int) -> AudioReport:
    db = frame_db(mono, TARGET_SR)
    if db.size == 0:
        raise ValueError("the recording is shorter than one frame")
    noise, speech = float(np.percentile(db, 10)), float(np.percentile(db, 90))
    # Speech is anything a third of the way from the noise to the speech level, and never
    # more than SPEECH_RANGE_DB under it: over digital silence, a faint tap would pass.
    floor = max(noise + max(6.0, (speech - noise) / 3), speech - SPEECH_RANGE_DB)
    loud = np.flatnonzero(db > floor)
    seconds = len(mono) / TARGET_SR
    lead = float(loud[0] * FRAME_S) if loud.size else seconds
    tail = seconds - float((loud[-1] + 1) * FRAME_S) if loud.size else seconds
    return AudioReport(
        seconds=seconds,
        source_rate=rate,
        channels=source.shape[0],
        loudness_dbfs=_dbfs(float(np.sqrt(np.mean(mono.astype(np.float64) ** 2)))),
        speech_dbfs=speech,
        noise_dbfs=noise,
        peak_dbfs=_dbfs(float(np.abs(source).max())),
        clipped_samples=int((np.abs(source) >= CLIPPED_LEVEL).sum()),
        lead_s=lead,
        tail_s=max(0.0, tail),
    )


def numbered_recordings(folder: Path) -> Iterator[tuple[int | None, Path]]:
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in RECORDING_EXTENSIONS:
            stem = path.stem.strip()
            yield (int(stem) if FILE_NUMBER_RE.fullmatch(stem) else None), path


def import_recordings(folder: Path, script: Path, out_dir: Path, speaker: str) -> ImportSummary:
    """Add a draft utterance to out_dir/gold.jsonl for each new recording.

    Lines already in the gold set, and their audio, are never rewritten. The recordings
    are only read.
    """
    lines = parse_script(script)
    gold_path = out_dir / GOLD_NAME
    summary = ImportSummary(gold_path)
    existing = read_jsonl(gold_path, GoldUtterance) if gold_path.is_file() else []
    have = {u.id for u in existing}

    by_number: dict[int, list[Path]] = {}
    for number, path in numbered_recordings(folder):
        if number is None:
            summary.skipped.append((path.name, "name is not a line number"))
        elif number not in lines:
            summary.skipped.append((path.name, f"the script has no line {number}"))
        else:
            by_number.setdefault(number, []).append(path)

    new: list[GoldUtterance] = []
    for number, paths in sorted(by_number.items()):
        if len(paths) > 1:
            for path in paths:
                summary.skipped.append((path.name, f"{len(paths)} files for line {number}"))
            continue
        path, line = paths[0], lines[number]
        clip_id = f"h{number:04d}"
        try:
            source, mono, rate = read_recording(path)
            summary.reports[clip_id] = measure(source, mono, rate)
        except (OSError, RuntimeError, ValueError) as e:
            summary.skipped.append((path.name, f"can't read audio: {e}"))
            continue
        entities, unmatched = script_entities(line)
        summary.unmatched += unmatched
        if clip_id in have:
            summary.kept.append(clip_id)
            continue
        audio_path = f"audio/{clip_id}.wav"
        write_wav(out_dir / audio_path, mono)
        new.append(
            GoldUtterance(
                id=clip_id,
                audio_path=audio_path,
                reference_text=line.text,
                tags=Tags(language_mix=LanguageMix.hi_en, speaker=speaker, entities=entities),
            )
        )
        summary.added.append(clip_id)

    if new:
        old = gold_path.read_bytes() if existing else b""
        if old and not old.endswith(b"\n"):
            old += b"\n"
        added = "".join(u.model_dump_json() + "\n" for u in new).encode("utf-8")
        out_dir.mkdir(parents=True, exist_ok=True)
        if not gold_path.exists():
            gold_path.touch()
        atomic_write(gold_path, old + added)
    return summary
