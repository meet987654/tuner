# Tuner

Tune your ASR for Indian calls. Indian voice-AI teams usually pick a speech-to-text vendor from a
demo or a public benchmark, but real calls are 8 kHz phone audio full of Hinglish, code-mixing and
entities like "2.5 lakh", phone numbers and PIN codes. Tuner lets you benchmark hosted vendors and
open models on your own call audio with Indian-aware scoring, fine-tune a small open model on your
data, and shadow-route a candidate beside your live vendor before you switch.

## Install

```bash
pip install -e ".[dev]"
pip install -e ".[whisper]"  # optional: local Whisper models via faster-whisper
pip install -e ".[shadow]"   # optional: the shadow-routing proxy (FastAPI + uvicorn)
pip install -e ".[vad]"      # optional: Silero VAD (pulls in torch); else energy VAD
tuner --help
```

## Usage

```bash
# Cut recordings into 0.8-20 s utterances at 16 kHz mono; writes data/manifest.jsonl
tuner ingest ./calls --out data/ --redact

# Already-clipped dataset: one utterance per file, keep each same-name .txt transcript
tuner ingest ./clips --out data/ --no-segment --redact

# Pick 300 utterances for the gold set, keeping the language and quality mix
tuner gold init data/ --sample 300 --stratify lang,quality

# Benchmark every system in the config; systems without an API key are skipped
tuner bench --config configs/bench.yaml
tuner report runs/kathbath-hindi-demo --format html   # or --format md

# Shadow-route: callers get the primary result, the candidate runs in the background
tuner shadow serve --config configs/shadow.yaml
tuner shadow report --db data/shadow/shadow.sqlite
```

Docs: [gold format](docs/gold-format.md), [scoring](docs/scoring.md),
[adapters](docs/adapters.md), [shadow routing](docs/shadow.md),
[demo data](docs/demo-data.md), [results](docs/results.md).

## Results

No benchmark numbers yet: the first run on the Kathbath Hindi demo set was interrupted
before it finished. See [docs/results.md](docs/results.md). When the numbers exist, they
come with these limits: read speech rather than phone calls, 20 speakers, Hindi only with
no Hinglish and few digits, and Kathbath reference transcripts that are not hand-corrected.

## Status: P3 code and P5 done, P3 numbers pending

Ingest, the gold-set format, the Indian normalizer and scorer, five adapters, `bench`,
`report` and the shadow proxy work. `gold serve` still prints "not implemented yet";
fine-tuning (P4) has not started. See [docs/PLAN.md](docs/PLAN.md) for the roadmap.
