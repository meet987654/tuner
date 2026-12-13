# Tuner

Tune your ASR for Indian calls. Indian voice-AI teams usually pick a speech-to-text vendor from a
demo or a public benchmark, but real calls are 8 kHz phone audio full of Hinglish, code-mixing and
entities like "2.5 lakh", phone numbers and PIN codes. Tuner lets you benchmark hosted vendors and
open models on your own call audio with Indian-aware scoring, fine-tune a small open model on your
data, and shadow-route a candidate beside your live vendor before you switch.

## Install

```bash
pip install -e ".[dev]"
pip install -e ".[vad]"   # optional: Silero VAD (pulls in torch); without it, energy VAD is used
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
```

See [docs/gold-format.md](docs/gold-format.md) for the gold-set format.

## Status: P2

Ingest, the gold-set format, the Indian normalizer and the scorer work (see
[docs/scoring.md](docs/scoring.md)). `gold serve`, `bench` and `report` still print
"not implemented yet". See [docs/PLAN.md](docs/PLAN.md) for the roadmap.
