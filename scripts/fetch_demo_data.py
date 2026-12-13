"""Fetch ~300 Hindi utterances from Kathbath (AI4Bharat) for the public Tuner demo.

Kathbath is read speech: people reading Hindi sentences aloud. AI4Bharat releases the
dataset under CC0 (their Hugging Face metadata says CC BY 4.0), so we credit them
either way. See docs/demo-data.md.

Before running:
  1. Log in to Hugging Face, accept the conditions at
     https://huggingface.co/datasets/ai4bharat/Kathbath
  2. Create a read token and set HF_TOKEN in your environment (never commit it).
  3. pip install -e ".[demo]"

Usage:
  python scripts/fetch_demo_data.py --out data/raw/kathbath_hindi --count 300
  tuner ingest data/raw/kathbath_hindi --out data/demo --no-segment
  tuner gold init data/demo --sample 300

Only the parquet row groups needed are downloaded (about 16 MB per 100 clips), from
evenly spaced parts of one validation shard, at a pinned dataset revision. Output is one
<fname>.wav plus <fname>.txt per utterance, and fetch_info.json describing the source.
Everything goes under data/, which is gitignored: never commit it.
"""

import argparse
import io
import json
import math
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import soundfile as sf

REPO_ID = "ai4bharat/Kathbath"
SHARD = "hindi/valid-00000-of-00002.parquet"
MIN_S, MAX_S = 0.8, 20.0


def pick_row_groups(total: int, needed: int) -> list[int]:
    """`needed` row-group indices spread evenly from first to last."""
    if needed >= total:
        return list(range(total))
    if needed == 1:
        return [0]
    return sorted({round(i * (total - 1) / (needed - 1)) for i in range(needed)})


def row_group_order(total: int, needed: int) -> list[int]:
    """Evenly spread groups first, then the rest in order, as top-ups if those run short."""
    spread = pick_row_groups(total, needed)
    return spread + [g for g in range(total) if g not in spread]


def audio_kind(data: bytes) -> str:
    """Container type from the first bytes."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    if data[4:8] == b"ftyp":
        return "m4a"
    return "unknown"


def safe_stem(fname: str) -> str:
    stem = Path(fname).stem
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)


def write_utterance(out: Path, stem: str, audio: bytes, text: str) -> float:
    """Write <stem>.wav and <stem>.txt. Returns duration in seconds."""
    kind = audio_kind(audio)
    if kind in ("m4a", "unknown"):
        raise ValueError(f"{stem}: unsupported audio container {kind!r}")
    wav_path = out / f"{stem}.wav"
    if kind == "wav":
        wav_path.write_bytes(audio)
        info = sf.info(wav_path)
        duration = info.frames / info.samplerate
    else:
        samples, sr = sf.read(io.BytesIO(audio), dtype="float32")
        sf.write(wav_path, samples, sr, subtype="PCM_16")
        duration = len(samples) / sr
    (out / f"{stem}.txt").write_text(text.strip() + "\n", encoding="utf-8")
    return duration


def iter_rows(table: Any) -> Iterator[dict[str, Any]]:
    yield from table.to_pylist()


def fetch(out: Path, count: int, force: bool) -> dict[str, Any]:
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi, HfFileSystem

    if out.exists() and any(out.iterdir()) and not force:
        raise SystemExit(f"{out} is not empty; pass --force to add to it")
    out.mkdir(parents=True, exist_ok=True)

    revision = HfApi().dataset_info(REPO_ID).sha
    fs = HfFileSystem()
    path = f"datasets/{REPO_ID}@{revision}/{SHARD}"
    written: list[dict[str, Any]] = []
    with fs.open(path, "rb", block_size=1 << 20) as f:
        pf = pq.ParquetFile(f)
        md = pf.metadata
        per_group = max(1, md.row_group(0).num_rows)
        groups = row_group_order(md.num_row_groups, math.ceil(count / per_group))
        used: list[int] = []
        for g in groups:
            if len(written) >= count:
                break
            used.append(g)
            table = pf.read_row_group(g, columns=["fname", "text", "audio_filepath", "duration"])
            for row in iter_rows(table):
                if len(written) >= count:
                    break
                if not (MIN_S <= (row["duration"] or 0) <= MAX_S):
                    continue
                stem = safe_stem(row["fname"])
                seconds = write_utterance(out, stem, row["audio_filepath"]["bytes"], row["text"])
                written.append({"stem": stem, "seconds": round(seconds, 3)})
            print(f"row group {g}: {len(written)} utterances so far", file=sys.stderr)

    info = {
        "source": f"https://huggingface.co/datasets/{REPO_ID}",
        "revision": revision,
        "shard": SHARD,
        "row_groups": used,
        "utterances": len(written),
        "total_seconds": round(sum(w["seconds"] for w in written), 1),
        "licence": "CC0 per AI4Bharat (IndicSUPERB README); Hugging Face metadata: CC BY 4.0",
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (out / "fetch_info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=Path("data/raw/kathbath_hindi"))
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    info = fetch(args.out, args.count, args.force)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
