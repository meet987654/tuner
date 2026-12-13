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

Only some parquet row groups are downloaded (about 16-19 MB per 100 clips): by default 4
evenly spaced groups from each of the two Hindi validation shards (about 140 MB), at a
pinned dataset revision. Clips are taken round-robin across groups to spread speakers. Output is one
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
SHARDS = ("hindi/valid-00000-of-00002.parquet", "hindi/valid-00001-of-00002.parquet")
COLUMNS = ["fname", "text", "audio_filepath", "duration"]
MIN_S, MAX_S = 0.8, 20.0


def pick_row_groups(total: int, needed: int) -> list[int]:
    """`needed` row-group indices spread evenly from first to last."""
    if needed >= total:
        return list(range(total))
    if needed == 1:
        return [0]
    return sorted({round(i * (total - 1) / (needed - 1)) for i in range(needed)})


def row_group_order(total: int, needed: int) -> list[int]:
    """Evenly spread indices first, then the rest in order, as top-ups if those run short."""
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


def round_robin(queues: list[list[int]]) -> Iterator[tuple[int, int]]:
    """(queue index, item) taking one item from each queue in turn until all are empty."""
    positions = [0] * len(queues)
    while any(p < len(q) for p, q in zip(positions, queues, strict=True)):
        for i, q in enumerate(queues):
            if positions[i] < len(q):
                yield i, q[positions[i]]
                positions[i] += 1


def fetch(out: Path, count: int, groups_per_shard: int, force: bool) -> dict[str, Any]:
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi, HfFileSystem

    if out.exists() and any(out.iterdir()) and not force:
        raise SystemExit(f"{out} is not empty; pass --force to add to it")
    out.mkdir(parents=True, exist_ok=True)

    revision = HfApi().dataset_info(REPO_ID).sha
    fs = HfFileSystem()
    tables: list[Any] = []
    used: list[dict[str, Any]] = []
    for shard in SHARDS:
        path = f"datasets/{REPO_ID}@{revision}/{shard}"
        with fs.open(path, "rb", block_size=1 << 20) as f:
            pf = pq.ParquetFile(f)
            for g in pick_row_groups(pf.metadata.num_row_groups, groups_per_shard):
                tables.append(pf.read_row_group(g, columns=COLUMNS))
                used.append({"shard": shard, "row_group": g})
                print(f"read {shard} row group {g}", file=sys.stderr)

    # Within each group, take rows from evenly spread positions first; across groups,
    # take one row from each in turn. Speakers are grouped in the files, so this spreads
    # the sample over as many of them as the downloaded groups contain.
    rows = [t.to_pylist() for t in tables]
    per_group = math.ceil(count / len(rows))
    queues = [row_group_order(len(r), min(per_group, len(r))) for r in rows]
    written: list[dict[str, Any]] = []
    for gi, ri in round_robin(queues):
        if len(written) >= count:
            break
        row = rows[gi][ri]
        if not (MIN_S <= (row["duration"] or 0) <= MAX_S):
            continue
        stem = safe_stem(row["fname"])
        seconds = write_utterance(out, stem, row["audio_filepath"]["bytes"], row["text"])
        written.append({"stem": stem, "seconds": round(seconds, 3)})

    info = {
        "source": f"https://huggingface.co/datasets/{REPO_ID}",
        "revision": revision,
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
    parser.add_argument("--groups-per-shard", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    info = fetch(args.out, args.count, args.groups_per_shard, args.force)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
