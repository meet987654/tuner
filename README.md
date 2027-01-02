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

# Correct the references and tag entities in the browser (127.0.0.1 only), with one system's output alongside
tuner gold serve data/gold
tuner gold serve data/gold --run runs/my-run --system whisper-small

# Benchmark every system in the config; systems without an API key are skipped
tuner bench --config configs/bench.yaml
tuner report runs/kathbath-hindi-demo --format html   # or --format md

# Same clips through a simulated phone line (8 kHz band limit), in its own run folder
tuner bench --config configs/bench-telephony.yaml --system whisper-small

# Same again with the G.711 mu-law codec on the 8 kHz line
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
- every utterance has at least one `amount`, `date`, `phone`, `pin`, `id` or `name` entity, so
  name-only clips pass;
- `amount`, `phone` and `pin` entities have a digits-only `value` (`"250000"` for
  "dhai lakh"), so every spoken or written form of the number scores the same.

If any rule fails, the run stops and lists each problem by utterance id. Then:

```bash
tuner bench --config configs/bench-hinglish.yaml
tuner report runs/hinglish-numbers --format html
```

A set of 100-200 utterances is enough to see entity errors, but CIs will be wide. These
runs report no WER: the score is entity accuracy on amounts, phones, PINs and IDs, strict
and sound-alike, with dates and names apart ([how](docs/scoring.md#hinglish-and-numbers-sets)).

## Results

Sarvam's hosted API and open models (AI4Bharat IndicConformer and Whisper, on a laptop CPU)
on the Kathbath Hindi demo set (300 clips, 27.5 min, 20 speakers). From
[`runs/kathbath-hindi-demo/`](runs/kathbath-hindi-demo/report.md):

| # | System | Language | WER norm % (95% CI) | CER norm % | WER raw % | Latency s/audio-min p50 / p95 | Outputs mostly Devanagari |
|---|---|---|---|---|---|---|---|
| 1 | sarvam-saaras-v4 (hosted) | `hi-IN` | 7.1 (6.0–8.3) | 2.1 | 16.6 | 4.39 / 7.47 (incl. network) | 300/300 |
| 2 | sarvam-saarika-v2.5 (hosted, deprecated) | `hi-IN` | 8.0 (6.8–9.3) | 2.4 | 13.5 | 5.14 / 9.43 (incl. network) | 300/300 |
| 3 | indicconformer-rnnt | `hi` | 8.6 (7.4–9.9) | 2.5 | 9.2 | 66.21 / 87.75 | 300/300 |
| 4 | indicconformer-ctc | `hi` | 9.0 (7.7–10.3) | 2.6 | 9.6 | 27.61 / 38.03 | 300/300 |
| 5 | whisper-large-v3-turbo | forced `hi` | 31.6 (29.6–33.7) | 10.5 | 33.5 | 218.97 / 336.90 | 299/300 |
| 6 | whisper-medium | forced `hi` | 39.6 (37.7–41.6) | 15.0 | 45.7 | 190.71 / 298.84 | 299/300 |
| 7 | whisper-small | forced `hi` | 52.7 (50.5–54.9) | 20.0 | 54.3 | 59.70 / 106.39 | 298/300 |
| 8 | whisper-tiny | forced `hi` | 99.0 (97.1–101.0) | 92.3 | 105.1 | 27.03 / 76.57 | 0/300 |
| 9 | whisper-base | forced `hi` | 99.1 (97.2–101.1) | 85.5 | 104.6 | 23.05 / 168.79 | 23/300 |

Read these numbers with care:

- Kathbath Hindi is read speech, not phone calls: 300 clips from 20 speakers.
- The references are Kathbath's own transcripts, not hand-corrected.
- There are no digits and no Hinglish, so entity accuracy is not measured.
- Every row set the language to Hindi; none used auto-detect.
- Open-model latency was measured on a laptop CPU. Sarvam's is its hosted API and includes
  network time, so the two can't be compared.
- Sarvam results are for the API versions served on 2026-12-19: `saaras:v4` and
  `saarika:v2.5`, which Sarvam marks as deprecated. Hosted models can change.

Sarvam `saaras:v4` has the lowest normalized WER, 7.1%. Its lead over IndicConformer RNNT is
small but clear: 1.5 points (95% CI 0.7 to 2.3). `saarika:v2.5` vs RNNT is not a clear
difference (0.6 points, −0.1 to 1.3).

Normalization removes formatting and spelling differences (punctuation, nukta and chandrabindu,
number words vs digits, listed spelling variants) from both texts before scoring. Raw WER
ranks the systems differently: RNNT 9.2%, CTC 9.6%, `saarika:v2.5` 13.5%, `saaras:v4` 16.6%.
The main cause is punctuation: Sarvam adds marks such as "।", and the references have none,
so each marked word counts as wrong.

`saaras:v4` differed from the reference only by spacing on 18 of 300 clips, such as
"लाल बहादुर" for "लालबहादुर". Normalization doesn't fix spacing, and WER counts each such split
as two errors, so read CER next to WER.

Sarvam's pay-as-you-go price is ₹0.49 per audio minute, excluding GST
([pricing page](https://docs.sarvam.ai/api/getting-started/pricing), checked 2026-12-19).
IndicConformer is free to self-host: no per-minute fee, but you pay for the hardware.

IndicConformer (`indic-conformer-600m-multilingual` at commit `2a77d30`) is far ahead of Whisper: RNNT
8.6% and CTC 9.0% normalized WER, against 31.6% for whisper-large-v3-turbo. The paired gap
to turbo is 23.0 points for RNNT (95% CI 21.3 to 24.8) and 22.6 for CTC (20.9 to 24.4), and
the per-system intervals don't overlap. RNNT vs CTC is not a clear difference (0.4 points,
−0.1 to 0.9). Both wrote Devanagari for all 300 clips.

CTC is about 2.4× faster than RNNT on CPU, with no clear accuracy difference.

Kathbath is a public dataset, so any of these models may have seen it in training.
IndicConformer and Kathbath are both from AI4Bharat, and IndicConformer's training data may
include Kathbath's train split, so this comparison is in-domain for IndicConformer. Sarvam may
have trained on Kathbath as well. We have no evidence that Whisper did, but OpenAI has not
published a list of its training datasets. These numbers are for Kathbath Hindi read speech, not Hindi ASR
in general. The 300 clips are from Kathbath's valid split
([`scripts/fetch_demo_data.py`](scripts/fetch_demo_data.py)).

Among Whisper models, turbo is the most accurate but the slowest on CPU int8 (turbo keeps large-v3's encoder and cuts the decoder from 32 to 4 layers, per the [openai/whisper-large-v3-turbo model card](https://huggingface.co/openai/whisper-large-v3-turbo); on CPU the encoder dominates): 8.0 points lower
normalized WER than whisper-medium (95% CI 6.5 to 9.5). Medium is 13.0 points lower than
whisper-small (11.3 to 14.8), but about 3× slower. Every gap between Whisper models is clear except tiny vs
base: no clear difference (−0.1 points, −2.6 to 2.4). tiny and base score around 99% because, even
with Hindi forced, they mostly don't write Devanagari: tiny wrote 296 of 300 outputs in
Latin script; base wrote 186 in Latin, 90 in Urdu script and 23 in Devanagari. Every
non-Devanagari word counts as wrong
([script counts](runs/kathbath-hindi-demo/script_counts.json)). Deepgram and Google were not
run (no API key). Details in [docs/results.md](docs/results.md).

### Telephony (simulated)

The same 300 clips resampled to 8 kHz and back, so nothing above 4 kHz reaches the model.
From [`runs/kathbath-hindi-telephony/`](runs/kathbath-hindi-telephony/compare_vs_clean.md),
`tuner compare` (clips matched by id, paired bootstrap over clips, 5000 resamples, seed 0):

| System | Clean WER norm % | Telephony WER norm % | Telephony CER norm % | WER change, points | 95% CI of paired difference | Excludes 0 |
|---|---|---|---|---|---|---|
| whisper-small | 52.7 | 54.5 | 21.0 | +1.8 | +0.5 to +3.0 | yes |
| whisper-medium | 39.6 | 40.9 | 15.6 | +1.3 | +0.2 to +2.4 | yes |
| indicconformer-ctc | 9.0 | 8.9 | 2.6 | -0.1 | -0.5 to +0.3 | no |
| indicconformer-rnnt | 8.6 | 8.5 | 2.4 | -0.1 | -0.5 to +0.3 | no |
| sarvam-saarika-v2.5 | 8.0 | 8.2 | 2.4 | +0.2 | -0.2 to +0.6 | no |
| sarvam-saaras-v4 | 7.1 | 7.1 | 2.1 | 0.0 | -0.4 to +0.4 | no |

An 8 kHz band limit alone raised Whisper's WER by 1.3–1.8 points (small and medium; paired
95% CIs exclude 0). IndicConformer and Sarvam showed no clear change (−0.1 to +0.2 points;
the CIs include 0).

### Telephony with the G.711 codec (simulated)

The same clips at 8 kHz, also encoded and decoded with G.711 mu-law. From
[`runs/kathbath-hindi-telephony-g711/`](runs/kathbath-hindi-telephony-g711/report.md),
`tuner compare` against the clean run and the plain 8 kHz telephony run (paired bootstrap
over clips, 5000 resamples, seed 0):

| System | G.711 WER norm % (95% CI) | G.711 CER norm % | WER vs clean, points (95% CI) | WER vs 8 kHz telephony, points (95% CI) |
|---|---|---|---|---|
| sarvam-saaras-v4 | 7.1 (6.0–8.3) | 2.1 | 0.0 (−0.4 to +0.4), no clear change | 0.0 (−0.1 to +0.1), no clear change |
| sarvam-saarika-v2.5 | 8.3 (7.0–9.6) | 2.5 | +0.3 (−0.1 to +0.7), no clear change | +0.1 (−0.1 to +0.2), no clear change |
| indicconformer-rnnt | 8.6 (7.3–9.9) | 2.5 | 0.0 (−0.4 to +0.4), no clear change | +0.1 (−0.1 to +0.3), no clear change |
| indicconformer-ctc | 9.0 (7.7–10.3) | 2.7 | 0.0 (−0.4 to +0.4), no clear change | +0.1 (−0.1 to +0.3), no clear change |
| whisper-medium | 41.1 (39.0–43.2) | 15.9 | +1.5 (+0.4 to +2.6) | +0.2 (−0.7 to +1.1), no clear change |
| whisper-small | 54.7 (52.5–56.9) | 21.2 | +2.0 (+0.9 to +3.1) | +0.2 (−0.6 to +1.1), no clear change |

The codec on top of the 8 kHz band limit made no clear change for any of the six systems.
Most of Whisper's loss against clean is already there with the 8 kHz band limit alone
(+1.8 and +1.3 points). The simulation includes the G.711 mu-law codec, but not packet loss,
jitter or line noise, so real phone calls are likely worse. Details in
[docs/results.md](docs/results.md).

Data: [Kathbath](https://huggingface.co/datasets/ai4bharat/Kathbath) by AI4Bharat
([paper](https://arxiv.org/abs/2208.11761)), credited per CC-BY-4.0 (the Hugging Face card);
the dataset paper lists CC0. See [docs/demo-data.md](docs/demo-data.md).

## Hinglish numbers: a small test (includes elevenlabs.io results)

Can these models get the amount, phone number, PIN or ID right when someone mixes Hindi and English? I recorded 60 made-up customer lines and scored 42 values, on clean audio and on simulated phone audio (G.711).

| System | Clean, exact | Clean, judged | Phone, exact | Phone, judged |
|---|---|---|---|---|
| ElevenLabs scribe_v3 | 42/42 | 42/42 | 42/42 | 42/42 |
| Sarvam saaras:v4 | 41/42 | 41/42 | 41/42 | 41/42 |
| IndicConformer RNNT | 36/42 | 42/42 | 38/42 | 42/42 |
| IndicConformer CTC | 29/42 | 42/42 | 38/42 | 41/42 |
| Whisper medium | 32/42 | 38/42 | 32/42 | 39/42 |
| Cartesia ink-whisper | 30/42 | 36/42 | 30/42 | 37/42 |
| Whisper turbo | 26/42 | 33/42 | 30/42 | 34/42 |

**Exact** is the automatic score, with rules frozen before the first run. **Judged** also counts answers where the spelling is off but a reader would still get the right value.

- ElevenLabs Scribe v3 got all 42 right and Sarvam got 41. That's one item, so there's no clear gap between them.
- IndicConformer gets the values right but often misspells number words, so it needs a cleanup step. On the judged score, there's no clear gap between it and Sarvam.
- Whisper turbo changes real values, even after spelling is ignored.

**Limits.** One speaker (me), 60 scripted lines and 42 scored values, so small gaps mean little. I judged the first set of answers myself with AI assistance, and changed five from Yes to No after seeing the scores. I corrected one answer-key value after all five systems tested then disagreed with it, and dropped one phone number because I couldn't confirm what I had said. ElevenLabs Scribe v3 and Cartesia ink-whisper were run a day later with the same rules and answer key. I judged their 15 new answers without AI suggestions, and I knew all 15 were Cartesia's. I changed one of them from Yes to No after a digit check. Some Yes answers had heavily misspelled number words. The recordings are private, so this test can't be fully reproduced. Full tables with 95% intervals are in runs/hinglish-summary/SUMMARY.md.

### Side test: Vani Ultra Realtime (speech recognition part only)

Not part of the ranking above. This tests only the speech recognition encoder of [Vani Ultra Realtime](https://github.com/subscriptions-vaniagent-com/vani-speech-speech-v1) by Kumar Gautam and Kumar Gagan (VaniAgent), licensed CC BY-NC 4.0, not the full speech-to-speech system. It is compared with the original NVIDIA Nemotron 3.5 ASR under the same settings.

| Human-judged, 42 items | Clean | Phone audio |
|---|---|---|
| Vani Ultra Realtime (speech recognition part only) | 40/42 | 39/42 |
| Original Nemotron 3.5 | 38/42 | 38/42 |

Under strict scoring, clean and phone, it was 34 and 34 for Vani, and 35 and 33 for the original. The test shows no clear difference between them.

Limits: one speaker (me), scripted lines, 42 items. I judged the misses myself, with model names hidden and no AI suggestions for the new answers, but I knew they came from these two models. Two answers, both Yes, were carried over from my first judging round, which was AI-assisted. Both models ran with a [56, 1] look-ahead, which is not in the model's supported list. Counts, versions and settings are in [runs/vani-hearing-summary/SUMMARY.md](runs/vani-hearing-summary/SUMMARY.md).

## Status: P3 and P5 done

Ingest, the gold-set format, the Indian normalizer and scorer, seven adapters, `bench`,
`report`, the `gold serve` correction page and the shadow proxy work. Fine-tuning
(P4) has not started. See [docs/PLAN.md](docs/PLAN.md) for the roadmap.
