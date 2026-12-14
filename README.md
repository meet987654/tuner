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

First run: open Whisper models on the Kathbath Hindi demo set (300 clips, 27.5 min,
20 speakers), laptop CPU, int8. From [`runs/kathbath-hindi-demo/`](runs/kathbath-hindi-demo/report.md):

| # | System | Language | WER norm % (95% CI) | CER norm % | Latency s/audio-min p50 / p95 | Outputs mostly Devanagari |
|---|---|---|---|---|---|---|
| 1 | whisper-small | forced `hi` | 52.7 (50.5–54.9) | 20.0 | 59.70 / 106.39 | 298/300 |
| 2 | whisper-tiny | forced `hi` | 99.0 (97.1–101.0) | 92.3 | 27.03 / 76.57 | 0/300 |
| 3 | whisper-base | forced `hi` | 99.1 (97.2–101.1) | 85.5 | 23.05 / 168.79 | 23/300 |

All rows passed `language="hi"` to Whisper; none used auto-detect. whisper-small is clearly
best. tiny and base are not clearly different, and even with Hindi forced they almost never
write Devanagari. A Roman-script word always counts as wrong against a Devanagari
reference, so their WER can't tell the wrong script apart from wrong words. Hosted vendors
(no API key) and IndicConformer (gated model) were not run. Limits: read speech rather than phone calls, 20 speakers, Hindi only with no
Hinglish and few digits (so no entity accuracy), and Kathbath reference transcripts that are
not hand-corrected. Details in [docs/results.md](docs/results.md).

## Status: P3 and P5 done

Ingest, the gold-set format, the Indian normalizer and scorer, five adapters, `bench`,
`report` and the shadow proxy work. `gold serve` still prints "not implemented yet";
fine-tuning (P4) has not started. See [docs/PLAN.md](docs/PLAN.md) for the roadmap.
