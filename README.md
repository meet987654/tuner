# Tuner

Tune your ASR for Indian calls. Indian voice-AI teams usually pick a speech-to-text vendor from a
demo or a public benchmark, but real calls are 8 kHz phone audio full of Hinglish, code-mixing and
entities like "2.5 lakh", phone numbers and PIN codes. Tuner lets you benchmark hosted vendors and
open models on your own call audio with Indian-aware scoring, fine-tune a small open model on your
data, and shadow-route a candidate beside your live vendor before you switch.

## Install

```bash
pip install -e ".[dev]"
tuner --help
```

## Status: P0

Package skeleton, CLI stubs and CI only. Every command prints "not implemented yet".
See [docs/PLAN.md](docs/PLAN.md) for the roadmap.
