# Tuner: project plan

Tagline: **Tune your ASR for Indian calls. Benchmark vendors on your own audio, fine-tune a small model, switch safely.**

## 1. The problem

Indian voice-AI teams (support bots, sales callers, helplines) pay per minute for speech-to-text.
They usually choose a vendor from a demo or a public benchmark, not from their own calls.
Real calls have what public benchmarks miss:

- 8 kHz phone audio, noise and crosstalk
- Hinglish and code-mixing, written in Devanagari or Roman script
- Entities that break call flows: rupee amounts (lakh, crore), phone numbers, PIN codes, IDs, names, dates

So teams can't answer: which vendor is best on *our* calls, where does it fail, would a small
self-hosted model be good enough and cheaper, and how do we switch without risking live calls?

## 2. What Tuner does

1. **Ingest**: take call recordings, resample, split into utterances, redact personal data.
2. **Gold set**: build a corrected reference set (start with 200-500 utterances), tagged by language mix, audio quality and entities.
3. **Benchmark**: run every vendor and open model on the same audio; score with Indian-aware normalization.
4. **Fine-tune** (v0.2): train a small open model on the team's data; score it on a held-out split it never saw.
5. **Shadow-route** (v0.3): run a candidate beside the live vendor on real traffic; recommend a switch only when it wins.

```mermaid
flowchart LR
  A[Recordings] --> B[Ingest]
  B --> C[Gold set]
  C --> D[Benchmark]
  C --> E[Fine-tune]
  E --> D
  D --> F[Report]
  F --> G[Shadow-route]
```

## 3. Scope

**v0.1 (in):** CLI, ingest, gold-set format and correction page, Indian normalizer, scorer, adapters
for 3 hosted vendors + 2 open models, HTML/Markdown report, demo on a public dataset.

**Later:** fine-tuning (v0.2), shadow-routing (v0.3), streaming latency, diarization, hosted multi-tenant service.

## 4. Metrics

| Metric | Definition |
| --- | --- |
| WER | (substitutions + deletions + insertions) / reference words |
| CER | Same at character level; fairer for Hindi spelling variants |
| Normalized WER | WER after the Indian normalizer ("₹2,50,000" = "2.5 lakh" = "dhai lakh"); report raw and normalized |
| Entity accuracy | Share of tagged entities transcribed exactly. **Headline metric** |
| Latency | p50 and p95 seconds per audio minute, same machine and network |
| Cost | Estimated cost per 1,000 audio minutes from each vendor's price page, with the date |
| Confidence | Paired bootstrap CIs over utterances (5,000 resamples, fixed seed) |

## 5. Data and privacy

- Private call audio and transcripts never enter this repo. The repo ships code, configs and a public-data demo.
- Redact phone numbers, account numbers, emails and names in stored transcripts.
- Teams must have the right to use recordings for evaluation and training. India's DPDP Act, 2023 covers personal data; the README states the user's responsibilities.
- Public demo data: AI4Bharat Kathbath or IndicVoices (check each licence first).

## 6. Systems to start with

Check current model names and prices at build time.

- Hosted: Deepgram (Nova-3, Hindi), Google Cloud Speech-to-Text (Chirp), Sarvam AI (Saarika)
- Open: Whisper via faster-whisper (small, large), AI4Bharat IndicConformer

## 7. Repo layout

```text
tuner/
  cli.py          # Typer commands
  ingest/         # resample, VAD segmentation, redaction
  gold/           # gold-set format, sampling, correction page
  normalize/      # Indian-aware normalizer + lexicon
  score/          # WER, CER, entity accuracy, bootstrap CIs
  adapters/       # base.py + one file per system
  report/         # HTML and Markdown reports
  finetune/       # v0.2
  shadow/         # v0.3
configs/          # example YAML
runs/             # committed benchmark outputs (public data only)
tests/            # pytest + fixtures/
docs/             # PLAN.md, gold-format.md, finetune.md
```

CLI:

```text
tuner ingest ./calls --out data/ --redact
tuner gold init data/ --sample 300 --stratify lang,quality
tuner gold serve data/gold
tuner bench --config configs/bench.yaml
tuner report runs/latest --format html
```

## 8. Phases

| Phase | Build | Done when |
| --- | --- | --- |
| P0 | Package skeleton, CLI stubs, CI | `tuner --help` works; ruff + pytest pass in GitHub Actions |
| P1 | Ingest + gold-set format | 300 public utterances ingested, segmented, tagged; `docs/gold-format.md` written |
| P2 | Normalizer + scorer | 60+ golden normalizer tests pass; WER/CER match jiwer on fixtures; CIs reproducible with a seed |
| P3 | Adapters + report | 5 systems benchmarked on one set; report has ranked table, CIs, per-tag breakdown, worst 20 per system |
| P4 (v0.2) | Fine-tune | LoRA Whisper-small trained on a free cloud GPU (Kaggle/Colab); held-out split enforced in code; result reported even if it loses |
| P5 (v0.3) | Shadow-route | FastAPI proxy returns the primary result immediately, runs the candidate in the background, logs both and the diff |
| P6 | Launch | README with a real results table, 2-minute demo video, write-up, PyPI release as `tuner-asr` |

No local GPU: P4 runs on Kaggle or Colab; everything else stays CPU-friendly.

## 9. Phase prompts

Run one per session. Review and understand each change before the next.

**P1**
```text
Read CLAUDE.md and docs/PLAN.md. Implement `tuner ingest <folder> --out <dir> [--redact]`: load
wav/mp3, resample to 16 kHz mono, segment with Silero VAD (fallback: energy-based) into 2-20 s
utterances, write manifest.jsonl (id, path, duration, source_file, start, end). With --redact,
mask phone numbers, account numbers and emails in any provided transcript. Define the gold-set
schema with Pydantic (id, audio_path, reference_text, tags: language_mix, audio_quality,
entities[]) and implement `tuner gold init --sample N --stratify lang,quality`. Tests with tiny
fixture audio. Write docs/gold-format.md in plain language.
```

**P2**
```text
Implement tuner/normalize: lowercase, strip punctuation, unify Devanagari/Roman spellings from
a lexicon file, canonicalise numbers and number words, handle lakh/crore ("2.5 lakh" = "250000"
= "dhai lakh"), phone numbers, PIN codes and dates. Write 60+ golden tests first in
tests/test_normalize.py. Then tuner/score: WER and CER via jiwer, entity accuracy from tagged
entities, paired bootstrap CIs (5,000 resamples, fixed seed). Report raw and normalized WER.
```

**P3**
```text
Create tuner/adapters/base.py with an ASRAdapter interface (transcribe(audio_path) -> text,
latency_s, cost_estimate). Implement adapters for Deepgram, Google Cloud Speech-to-Text, Sarvam
AI, faster-whisper and AI4Bharat IndicConformer; keys from env only. Cache results per (system,
audio hash) in SQLite. Implement `tuner bench --config` and `tuner report` (HTML + Markdown):
ranked table with CIs, per-tag breakdown, worst 20 examples per system. Tests use recorded
fixtures only.
```

**P4**
```text
Add tuner/finetune: a script plus a Kaggle/Colab notebook to LoRA fine-tune Whisper-small on the
gold set's train split. Enforce a held-out split in code. Register the result as an adapter and
benchmark it with the same report. Write docs/finetune.md: steps, GPU, time, results (even if it
loses).
```

**P5**
```text
Add tuner/shadow: a FastAPI proxy that returns the primary adapter's result immediately and
sends the same audio to a candidate adapter in the background. Log both transcripts, latencies
and a diff to SQLite. Add `tuner shadow report` with agreement rate and disagreements. The caller
must never wait on or see the candidate.
```

## 10. Honest limits

- The public demo uses public data; results on a team's own calls will differ, which is the point.
- A few hundred utterances give wide confidence intervals; always report them.
- Vendor prices and models change; every report records dates and versions.
- Fine-tuning needs consented data; without it, P4 is shown on public data only.
