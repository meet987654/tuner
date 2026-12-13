"""`tuner ingest`: recordings in, 16 kHz mono utterances plus manifest.jsonl out."""

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from tuner.ingest.audio import TARGET_SR, find_audio_files, load_audio, write_wav
from tuner.ingest.manifest import MANIFEST_NAME, ManifestEntry
from tuner.ingest.redact import redact
from tuner.ingest.vad import Region, VadMethod, frame_db, speech_regions, to_utterances
from tuner.jsonl import write_jsonl

MAX_SNR_DB = 60.0


@dataclass
class IngestSummary:
    files: int = 0
    utterances: int = 0
    seconds: float = 0.0
    vad_used: set[str] = field(default_factory=set)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    unaligned_transcripts: list[str] = field(default_factory=list)


def file_id(relative: Path) -> str:
    """Stable id from a path relative to the input folder: "a/b c.wav" -> "a__b_c"."""
    stem = relative.with_suffix("").as_posix().replace("/", "__")
    return re.sub(r"[^\w-]+", "_", stem)


def read_transcript(audio_path: Path) -> str | None:
    """Transcript from a .txt file with the same name next to the audio, if any."""
    sidecar = audio_path.with_suffix(".txt")
    if not sidecar.is_file():
        return None
    text = " ".join(sidecar.read_text(encoding="utf-8").split())
    return text or None


def estimate_snr_db(segment: np.ndarray, noise_floor_db: float) -> float:
    """Loud speech level (90th percentile frame) above the recording's noise floor."""
    db = frame_db(segment, TARGET_SR)
    if db.size == 0:
        return 0.0
    return float(np.clip(np.percentile(db, 90) - noise_floor_db, 0.0, MAX_SNR_DB))


def _check_unique_ids(src: Path, files: list[Path]) -> None:
    seen: dict[str, Path] = {}
    for f in files:
        rel = f.relative_to(src)
        fid = file_id(rel)
        if fid in seen:
            raise ValueError(f"{seen[fid]} and {rel} would get the same id {fid!r}; rename one")
        seen[fid] = rel


def ingest_folder(
    src: Path,
    out: Path,
    *,
    redact_text: bool = False,
    vad_method: VadMethod = "auto",
    min_s: float = 2.0,
    max_s: float = 20.0,
    force: bool = False,
) -> IngestSummary:
    """Segment every wav/mp3 under src into utterances under out, and write the manifest.

    If a recording has a same-name .txt transcript and fits in one utterance (min_s to
    max_s), it is kept whole with its transcript. Longer recordings are segmented by VAD
    and their transcripts are left out, since they can't be aligned to the pieces.
    """
    manifest_path = out / MANIFEST_NAME
    if manifest_path.exists() and not force:
        raise FileExistsError(f"{manifest_path} exists; pass --force to overwrite")

    out_resolved = out.resolve()
    files = [f for f in find_audio_files(src) if out_resolved not in f.resolve().parents]
    _check_unique_ids(src, files)

    summary = IngestSummary()
    entries: list[ManifestEntry] = []
    for path in files:
        rel = path.relative_to(src)
        try:
            audio, source_sr = load_audio(path)
        except Exception as e:  # unreadable or corrupt file: report and carry on
            summary.skipped.append((rel.as_posix(), f"unreadable ({e})"))
            continue
        summary.files += 1

        transcript = read_transcript(path)
        if transcript is not None and redact_text:
            transcript = redact(transcript)

        duration = len(audio) / TARGET_SR
        text: str | None = None
        if transcript is not None and duration <= max_s:
            if duration < min_s:
                summary.skipped.append((rel.as_posix(), f"shorter than {min_s:g} s"))
                continue
            spans, method, text = [Region(0.0, duration)], "none", transcript
        else:
            regions, method = speech_regions(audio, TARGET_SR, vad_method)
            spans = to_utterances(regions, min_s=min_s, max_s=max_s)
            if transcript is not None:
                summary.unaligned_transcripts.append(rel.as_posix())
            if not spans:
                summary.skipped.append((rel.as_posix(), "no speech found"))
                continue
        summary.vad_used.add(method)

        db = frame_db(audio, TARGET_SR)
        noise_floor_db = float(np.percentile(db, 10)) if db.size else 0.0
        fid = file_id(rel)
        for index, span in enumerate(spans, start=1):
            first = int(round(span.start * TARGET_SR))
            last = min(int(round(span.end * TARGET_SR)), len(audio))
            segment = audio[first:last]
            uid = f"{fid}_{index:04d}"
            rel_wav = f"audio/{uid}.wav"
            write_wav(out / rel_wav, segment)
            entries.append(
                ManifestEntry(
                    id=uid,
                    path=rel_wav,
                    duration=round(len(segment) / TARGET_SR, 3),
                    source_file=rel.as_posix(),
                    start=round(first / TARGET_SR, 3),
                    end=round(last / TARGET_SR, 3),
                    source_sample_rate=source_sr,
                    snr_db=round(estimate_snr_db(segment, noise_floor_db), 1),
                    vad=method,
                    text=text,
                )
            )
            summary.utterances += 1
            summary.seconds += len(segment) / TARGET_SR

    write_jsonl(manifest_path, entries)
    return summary
