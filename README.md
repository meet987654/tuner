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

# Same clips through a simulated phone line (8 kHz band limit), in its own run folder
tuner bench --config configs/bench-telephony.yaml --system whisper-small

# Same again with the G.711 mu-law codec on the 8 kHz line (config only; not yet run)
tuner bench --config configs/bench-telephony-g711.yaml --system whisper-small

# Paired WER change between two runs of the same clips, with a 95% CI
tuner compare runs/kathbath-hindi-demo runs/kathbath-hindi-telephony

# Shadow-route: callers get the primary result, the candidate runs in the background
tuner shadow serve --config configs/shadow.yaml
tuner shadow report --db data/shadow/shadow.sqlite
```

Docs: [gold format](docs/gold-format.md), [scoring](docs/scoring.md),
[adapters](docs/adapters.md), [shadow routing](docs/shadow.md),
[demo data](docs/demo-data.md), [results](docs/results.md).

## Hinglish and numbers test set

The public demo set is read Hindi with few digits. Real calls are code-mixed and full of
amounts, dates and phone numbers, so Tuner has a profile for a small set of exactly that.
No such set ships with the repo: you build it from your own (consented, redacted) calls,
and it stays under `data/`, which git ignores.

Layout, the same as any gold set ([gold format](docs/gold-format.md)):

```text
data/hinglish/gold/
  gold.jsonl        one utterance per line
  audio/*.wav       the clips, 2-20 s each
```

One line (made-up example, shown over several lines):

```json
{"id": "h0007", "audio_path": "audio/h0007.wav",
 "reference_text": "मुझे 2.5 lakh का loan 15 March तक चाहिए",
 "tags": {"language_mix": "hi-en", "audio_quality": "fair",
          "entities": [{"type": "amount", "text": "2.5 lakh", "value": "250000"},
                       {"type": "date", "text": "15 March", "value": null}],
          "labels": []},
 "status": "corrected"}
```

Write each word in the script the speaker used: Hindi words in Devanagari, English words
in Roman script. `configs/bench-hinglish.yaml` sets `gold_profile: hinglish-numbers`, and
`tuner bench` then checks the set before any system runs:

- every utterance is `corrected` (a person checked text and tags);
- `language_mix` is `hi-en`, `hi` or `en`, and at least one utterance is `hi-en`;
- every utterance has an `amount`, `date`, `phone`, `pin` or `id` entity;
- `amount`, `phone` and `pin` entities have a digits-only `value` (`"250000"` for
  "dhai lakh"), so every spoken or written form of the number scores the same.

If any rule fails, the run stops and lists each problem by utterance id. Then:

```bash
tuner bench --config configs/bench-hinglish.yaml
tuner report runs/hinglish-numbers --format html
```

A set of 100-200 utterances is enough to see entity errors, but CIs will be wide. Read
entity accuracy (one figure over all entity types for now) before WER.

## Results

Open Whisper models on the Kathbath Hindi demo set (300 clips, 27.5 min, 20 speakers),
laptop CPU, int8. From [`runs/kathbath-hindi-demo/`](runs/kathbath-hindi-demo/report.md):

| # | System | Language | WER norm % (95% CI) | CER norm % | Latency s/audio-min p50 / p95 | Outputs mostly Devanagari |
|---|---|---|---|---|---|---|
| 1 | whisper-large-v3-turbo | forced `hi` | 31.6 (29.6–33.7) | 10.5 | 218.97 / 336.90 | 299/300 |
| 2 | whisper-medium | forced `hi` | 39.6 (37.7–41.6) | 15.0 | 190.71 / 298.84 | 299/300 |
| 3 | whisper-small | forced `hi` | 52.7 (50.5–54.9) | 20.0 | 59.70 / 106.39 | 298/300 |
| 4 | whisper-tiny | forced `hi` | 99.0 (97.1–101.0) | 92.3 | 27.03 / 76.57 | 0/300 |
| 5 | whisper-base | forced `hi` | 99.1 (97.2–101.1) | 85.5 | 23.05 / 168.79 | 23/300 |

Read these numbers with care:

- Kathbath Hindi is read speech, not phone calls: 300 clips from 20 speakers.
- The references are Kathbath's own transcripts, not hand-corrected.
- There are no digits and no Hinglish, so entity accuracy is not measured.
- Every row forced the language to `hi`; none used auto-detect.
- Latency was measured on a laptop CPU. It can't be compared with GPU or hosted APIs.

Turbo is the most accurate but the slowest on CPU int8 (turbo keeps large-v3's encoder and cuts the decoder from 32 to 4 layers, per the [openai/whisper-large-v3-turbo model card](https://huggingface.co/openai/whisper-large-v3-turbo); on CPU the encoder dominates): 8.0 points lower
normalized WER than whisper-medium (95% CI 6.5 to 9.5). Medium is 13.0 points lower than
whisper-small (11.3 to 14.8), but about 3× slower. Every pairwise gap is clear except tiny vs
base: no clear difference (−0.1 points, −2.6 to 2.4). tiny and base score around 99% because, even
with Hindi forced, they mostly don't write Devanagari: tiny wrote 296 of 300 outputs in
Latin script; base wrote 186 in Latin, 90 in Urdu script and 23 in Devanagari. Every
non-Devanagari word counts as wrong
([script counts](runs/kathbath-hindi-demo/script_counts.json)). Hosted vendors (no API key)
and IndicConformer (gated model) were not run. Details in [docs/results.md](docs/results.md).

### Telephony (simulated)

The same 300 clips resampled to 8 kHz and back, so nothing above 4 kHz reaches the model.
From [`runs/kathbath-hindi-telephony/`](runs/kathbath-hindi-telephony/compare_vs_clean.md),
`tuner compare` (clips matched by id, paired bootstrap over clips, 5000 resamples, seed 0):

| System | Clean WER norm % | Telephony WER norm % | Change, points | 95% CI of paired difference | Excludes 0 |
|---|---|---|---|---|---|
| whisper-small | 52.7 | 54.5 | +1.8 | +0.5 to +3.0 | yes |
| whisper-medium | 39.6 | 40.9 | +1.3 | +0.2 to +2.4 | yes |

An 8 kHz band limit alone raised WER by 1.3–1.8 points (small and medium; paired 95% CIs exclude 0). This simulation has no codec compression, packet loss or line noise, so real phone calls are likely worse.

Data: [Kathbath](https://huggingface.co/datasets/ai4bharat/Kathbath) by AI4Bharat
([paper](https://arxiv.org/abs/2208.11761)), credited per CC-BY-4.0 (the Hugging Face card);
the dataset paper lists CC0. See [docs/demo-data.md](docs/demo-data.md).

## Status: P3 and P5 done

Ingest, the gold-set format, the Indian normalizer and scorer, five adapters, `bench`,
`report` and the shadow proxy work. `gold serve` still prints "not implemented yet";
fine-tuning (P4) has not started. See [docs/PLAN.md](docs/PLAN.md) for the roadmap.
