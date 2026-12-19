# Results

Numbers in this file come only from runs committed under `runs/`. Each table names its run.

## Kathbath Hindi demo set (2026-12-15, IndicConformer added 2026-12-17, Sarvam 2026-12-19)

Run: [`runs/kathbath-hindi-demo/`](../runs/kathbath-hindi-demo/) (full report:
[report.md](../runs/kathbath-hindi-demo/report.md), [report.html](../runs/kathbath-hindi-demo/report.html)).
300 clips, 27.5 min, 20 speakers; see [demo-data.md](demo-data.md). References are Kathbath
reference transcripts, not hand-corrected. 95% intervals are a paired bootstrap over
utterances (5000 resamples, seed 0).

Data: [Kathbath](https://huggingface.co/datasets/ai4bharat/Kathbath) by AI4Bharat
([paper](https://arxiv.org/abs/2208.11761)), credited per CC-BY-4.0 (the Hugging Face card);
the dataset paper lists CC0. Licence details in [demo-data.md](demo-data.md#licence).

| # | System | Language | WER norm % (95% CI) | CER norm % | Spacing only | WER raw % | Latency s/audio-min p50 / p95 | Outputs mostly Devanagari | Failures |
|---|---|---|---|---|---|---|---|---|---|
| 1 | sarvam-saaras-v4 (hosted) | `hi-IN` | 7.1 (6.0–8.3) | 2.1 | 18/300 | 16.6 | 4.39 / 7.47 (incl. network) | 300/300 | 0 |
| 2 | sarvam-saarika-v2.5 (hosted, deprecated) | `hi-IN` | 8.0 (6.8–9.3) | 2.4 | 13/300 | 13.5 | 5.14 / 9.43 (incl. network) | 300/300 | 0 |
| 3 | indicconformer-rnnt | `hi` | 8.6 (7.4–9.9) | 2.5 | 11/300 | 9.2 | 66.21 / 87.75 | 300/300 | 0 |
| 4 | indicconformer-ctc | `hi` | 9.0 (7.7–10.3) | 2.6 | 11/300 | 9.6 | 27.61 / 38.03 | 300/300 | 0 |
| 5 | whisper-large-v3-turbo | forced `hi` | 31.6 (29.6–33.7) | 10.5 | 2/300 | 33.5 | 218.97 / 336.90 | 299/300 | 0 |
| 6 | whisper-medium | forced `hi` | 39.6 (37.7–41.6) | 15.0 | 0/300 | 45.7 | 190.71 / 298.84 | 299/300 | 0 |
| 7 | whisper-small | forced `hi` | 52.7 (50.5–54.9) | 20.0 | 0/300 | 54.3 | 59.70 / 106.39 | 298/300 | 0 |
| 8 | whisper-tiny | forced `hi` | 99.0 (97.1–101.0) | 92.3 | 0/300 | 105.1 | 27.03 / 76.57 | 0/300 | 0 |
| 9 | whisper-base | forced `hi` | 99.1 (97.2–101.1) | 85.5 | 0/300 | 104.6 | 23.05 / 168.79 | 23/300 | 0 |

"Spacing only" counts outputs that match the reference once spaces are removed (both
normalized), but not before.

Read these numbers with care:

- Kathbath Hindi is read speech, not phone calls: 300 clips from 20 speakers.
- The references are Kathbath's own transcripts, not hand-corrected.
- There are no digits and no Hinglish, so entity accuracy is not measured.
- Every row set the language to Hindi; none used auto-detect.
- Open-model latency was measured on a laptop CPU. Sarvam's is its hosted API and includes
  network time, so the two can't be compared.

The five Whisper rows are faster-whisper 1.2.1, int8, beam 5, 6 CPU threads, one file at a
time on a 12-CPU Windows laptop, each passed `language="hi"`. The two IndicConformer rows
are AI4Bharat's `indic-conformer-600m-multilingual` at commit `2a77d30` (recorded in
`run.json`), one model with two decoders (CTC and RNNT), `language="hi"`, on the same
laptop CPU. The two Sarvam rows used its hosted REST API with `hi-IN`, as served on 2026-12-19:
`saaras:v4` (mode `transcribe`) and `saarika:v2.5`, which Sarvam marks as deprecated. Their
latency includes network time from that laptop, but not rate-limit waits or failed attempts.
Entity accuracy is "n/a" (the set has no entities).
"Outputs mostly Devanagari" counts outputs where more than half the letters
are Devanagari, over all 300 clips.

Sarvam's pay-as-you-go price is ₹0.49 per audio minute, excluding GST
([pricing page](https://docs.sarvam.ai/api/getting-started/pricing), checked 2026-12-19).
IndicConformer is free to self-host: no per-minute fee, but you pay for the hardware.

What the numbers say:

- **Sarvam `saaras:v4` has the lowest normalized WER, by a small but clear margin**: 1.5 points
  lower than IndicConformer RNNT (95% CI 0.7 to 2.3), 1.9 lower than CTC (1.2 to 2.7) and
  0.9 lower than `saarika:v2.5` (0.3 to 1.5).
- **`saarika:v2.5` vs RNNT: no clear difference** (saarika 0.6 points lower, −0.1 to 1.3). It is
  1.0 point lower than CTC (0.3 to 1.6).
- **The ranking depends on normalization.** Normalization removes formatting and spelling differences (punctuation, nukta and chandrabindu,
  number words vs digits, listed spelling variants) from both texts before scoring. Raw WER
  ranks the systems differently: RNNT 9.2%, CTC 9.6%, `saarika:v2.5` 13.5%, `saaras:v4` 16.6%.
  The main cause is punctuation: Sarvam adds marks such as "।", and the references have none,
  so each marked word counts as wrong.
  See [scoring.md](scoring.md) for every rule.
- **Some of Sarvam's errors are only spacing.** `saaras:v4` differed from the reference only by
  spacing on 18 of 300 clips (`saarika:v2.5` on 13, each IndicConformer decoder on 11), such as
  "लाल बहादुर" for "लालबहादुर". Normalization doesn't fix spacing, and WER counts each such split
  as two errors; CER counts one space, so read the two together.
- **IndicConformer is far ahead of every Whisper model**: RNNT 8.6% and CTC 9.0% normalized
  WER, against 31.6% for whisper-large-v3-turbo. The paired gap to turbo is 23.0 points for
  RNNT (95% CI 21.3 to 24.8) and 22.6 for CTC (20.9 to 24.4); the per-system intervals
  don't overlap either (RNNT 7.4–9.9, CTC 7.7–10.3, turbo 29.6–33.7).
- **RNNT vs CTC: no clear difference** (RNNT 0.4 points lower, −0.1 to 0.9). CTC is about 2.4× faster than RNNT on CPU, with no clear accuracy difference. p50
  latency is 27.61 vs 66.21 s per audio minute; both are faster than turbo (218.97).
- **IndicConformer wrote Devanagari for all 300 clips**, with both decoders.
- **Read the gaps with care.** Kathbath is a public dataset, so any of these models may have seen it in training.
  IndicConformer and Kathbath are both from AI4Bharat, and IndicConformer's training data may
  include Kathbath's train split, so this comparison is in-domain for IndicConformer. Sarvam may
  have trained on Kathbath as well. We have no evidence that Whisper did, but OpenAI has not
  published a list of its training datasets. These numbers are for Kathbath Hindi read speech, not Hindi ASR in general. The 300 clips here come from Kathbath's **valid** split, not train (`SHARDS` in [scripts/fetch_demo_data.py](../scripts/fetch_demo_data.py)).
- **whisper-large-v3-turbo is the best Whisper**: 8.0 points lower normalized WER than
  whisper-medium (95% CI 6.5 to 9.5) and 21.1 lower than whisper-small (19.4 to 22.8).
- **Turbo is the most accurate Whisper but the slowest system on CPU int8** (turbo keeps large-v3's encoder and cuts the decoder from 32 to 4 layers, per the [openai/whisper-large-v3-turbo model card](https://huggingface.co/openai/whisper-large-v3-turbo); on CPU the encoder dominates): p50 218.97
  s per audio minute, against 190.71 for medium and 59.70 for small.
- **whisper-medium is clearly second**: 13.0 points lower than whisper-small (11.3 to
  14.8), 59.3 lower than tiny (56.8 to 61.9) and 59.5 lower than base (56.8 to 62.0). It is
  about 3× slower than small on this CPU.
- **whisper-small is clearly third**: 46.3 points lower than tiny (43.6 to 49.0) and 46.4
  lower than base (43.7 to 49.1).
- **tiny vs base: no clear difference** (−0.1 points, −2.6 to 2.4). With RNNT vs CTC,
  and `saarika:v2.5` vs RNNT, these are the only three of the 36 pairwise gaps in the report
  whose 95% interval includes zero.
- **tiny and base score around 99% because they mostly don't write Devanagari**, even with
  Hindi forced. Counted over all 300 outputs by dominant script
  ([script_counts.json](../runs/kathbath-hindi-demo/script_counts.json)):

  | System | Devanagari | Latin | Urdu script | Other / empty |
  |---|---|---|---|---|
  | sarvam-saaras-v4 | 300 | 0 | 0 | 0 |
  | sarvam-saarika-v2.5 | 300 | 0 | 0 | 0 |
  | indicconformer-rnnt | 300 | 0 | 0 | 0 |
  | indicconformer-ctc | 300 | 0 | 0 | 0 |
  | whisper-large-v3-turbo | 299 | 1 | 0 | 0 |
  | whisper-medium | 299 | 1 | 0 | 0 |
  | whisper-small | 298 | 2 | 0 | 0 |
  | whisper-tiny | 0 | 296 | 0 | 4 |
  | whisper-base | 23 | 186 | 90 | 1 |

  tiny writes Latin script (Roman-script Hindi or English); base writes Latin or Urdu
  script. A non-Devanagari word always counts as wrong against a Devanagari reference, so
  their WER can't tell the wrong script apart from wrong words.
- WER can pass 100% because repeated or invented words count as insertions.
- Latency is wall-clock seconds per minute of audio, measured on this laptop. For the open
  models it is not a server or GPU figure.

Not in this table:

| System | Why |
|---|---|
| Deepgram nova-3, Google Chirp 3 | skipped: no API key. Adapters tested against synthetic fixture responses only. |

## Telephony: the same clips through an 8 kHz band limit (2026-12-16, IndicConformer 2026-12-17, Sarvam 2026-12-19)

Run: [`runs/kathbath-hindi-telephony/`](../runs/kathbath-hindi-telephony/) (full report:
[report.md](../runs/kathbath-hindi-telephony/report.md)). Each clip was resampled to 8 kHz
mono and back to 16 kHz before transcription, so nothing above 4 kHz reached the model.
Same 300 clips, same references, same model settings as the clean run.

Clean vs telephony, from
[compare_vs_clean.md](../runs/kathbath-hindi-telephony/compare_vs_clean.md) (`tuner compare`).
Clips are matched by id; the 95% interval is a paired bootstrap over clips (5000 resamples,
seed 0), each resample drawing the same clips for both runs.

| System | Clips | Clean WER norm % | Telephony WER norm % | Telephony CER norm % | WER change, points | 95% CI of paired difference | Excludes 0 | Resamples where telephony is worse |
|---|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 52.7 | 54.5 | 21.0 | +1.8 | +0.5 to +3.0 | yes | 99.6% |
| whisper-medium | 300 | 39.6 | 40.9 | 15.6 | +1.3 | +0.2 to +2.4 | yes | 98.8% |
| indicconformer-ctc | 300 | 9.0 | 8.9 | 2.6 | -0.1 | -0.5 to +0.3 | no | 24.3% |
| indicconformer-rnnt | 300 | 8.6 | 8.5 | 2.4 | -0.1 | -0.5 to +0.3 | no | 35.7% |
| sarvam-saarika-v2.5 | 300 | 8.0 | 8.2 | 2.4 | +0.2 | -0.2 to +0.6 | no | 85.0% |
| sarvam-saaras-v4 | 300 | 7.1 | 7.1 | 2.1 | 0.0 | -0.4 to +0.4 | no | 47.0% |

CER is from [scores.json](../runs/kathbath-hindi-telephony/scores.json).

An 8 kHz band limit alone raised Whisper's WER by 1.3–1.8 points (small and medium; paired
95% CIs exclude 0). IndicConformer and Sarvam showed no clear change (−0.1 to +0.2 points;
the CIs include 0). On this audio `saaras:v4` is 1.4 points lower than RNNT (0.7 to 2.2);
`saarika:v2.5` vs RNNT is not a clear difference (0.3 lower, −0.5 to 1.0). This run has the band limit only; the G.711 mu-law codec is added in the
next section.

The band limit did not push any model off Devanagari: 299/300 outputs were mostly
Devanagari for whisper-small and whisper-medium, and 300/300 for both IndicConformer
decoders and both Sarvam models ([script_counts.json](../runs/kathbath-hindi-telephony/script_counts.json)).
whisper-tiny, whisper-base and whisper-large-v3-turbo were not run on telephony audio.

## Telephony with the G.711 mu-law codec (2026-12-18, Sarvam 2026-12-19)

Run: [`runs/kathbath-hindi-telephony-g711/`](../runs/kathbath-hindi-telephony-g711/) (full
report: [report.md](../runs/kathbath-hindi-telephony-g711/report.md)). Each clip was
resampled to 8 kHz mono, encoded and decoded with G.711 mu-law (8 bits a sample), then
resampled back to 16 kHz. Same 300 clips, same references, same model settings as the clean
and telephony runs. Normalized WER and CER on the G.711 audio, with 95% intervals for WER, from
[scores.json](../runs/kathbath-hindi-telephony-g711/scores.json):

| System | G.711 WER norm % (95% CI) | G.711 CER norm % | Outputs mostly Devanagari | Latin | Urdu script | Failures |
|---|---|---|---|---|---|---|
| sarvam-saaras-v4 | 7.1 (6.0–8.3) | 2.1 | 300/300 | 0 | 0 | 0 |
| sarvam-saarika-v2.5 | 8.3 (7.0–9.6) | 2.5 | 300/300 | 0 | 0 | 0 |
| indicconformer-rnnt | 8.6 (7.3–9.9) | 2.5 | 300/300 | 0 | 0 | 0 |
| indicconformer-ctc | 9.0 (7.7–10.3) | 2.7 | 300/300 | 0 | 0 | 0 |
| whisper-medium | 41.1 (39.0–43.2) | 15.9 | 298/300 | 2 | 0 | 0 |
| whisper-small | 54.7 (52.5–56.9) | 21.2 | 299/300 | 1 | 0 | 0 |

Clean vs G.711, from
[compare_vs_clean.md](../runs/kathbath-hindi-telephony-g711/compare_vs_clean.md)
(`tuner compare`, clips matched by id, paired bootstrap over clips, 5000 resamples, seed 0):

| System | Clips | Clean WER norm % | G.711 WER norm % | Change, points | 95% CI of paired difference | Excludes 0 | Resamples where G.711 is worse |
|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 52.7 | 54.7 | +2.0 | +0.9 to +3.1 | yes | 100.0% |
| whisper-medium | 300 | 39.6 | 41.1 | +1.5 | +0.4 to +2.6 | yes | 99.8% |
| indicconformer-ctc | 300 | 9.0 | 9.0 | 0.0 | -0.4 to +0.4 | no | 40.9% |
| indicconformer-rnnt | 300 | 8.6 | 8.6 | 0.0 | -0.4 to +0.4 | no | 53.1% |
| sarvam-saarika-v2.5 | 300 | 8.0 | 8.3 | +0.3 | -0.1 to +0.7 | no | 89.8% |
| sarvam-saaras-v4 | 300 | 7.1 | 7.1 | 0.0 | -0.4 to +0.4 | no | 47.1% |

Plain 8 kHz telephony vs G.711, which isolates what the codec itself adds, from
[compare_vs_telephony.md](../runs/kathbath-hindi-telephony-g711/compare_vs_telephony.md):

| System | Clips | Telephony WER norm % | G.711 WER norm % | Change, points | 95% CI of paired difference | Excludes 0 | Resamples where G.711 is worse |
|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 54.5 | 54.7 | +0.2 | -0.6 to +1.1 | no | 68.0% |
| whisper-medium | 300 | 40.9 | 41.1 | +0.2 | -0.7 to +1.1 | no | 65.6% |
| indicconformer-ctc | 300 | 8.9 | 9.0 | +0.1 | -0.1 to +0.3 | no | 80.4% |
| indicconformer-rnnt | 300 | 8.5 | 8.6 | +0.1 | -0.1 to +0.3 | no | 75.3% |
| sarvam-saarika-v2.5 | 300 | 8.2 | 8.3 | +0.1 | -0.1 to +0.2 | no | 72.2% |
| sarvam-saaras-v4 | 300 | 7.1 | 7.1 | 0.0 | -0.1 to +0.1 | no | 38.8% |

The 8 kHz line plus G.711 raised Whisper's WER by 1.5–2.0 points over clean (small and
medium; paired 95% CIs exclude 0). IndicConformer (0.0 points for both
decoders) and Sarvam (0.0 and +0.3) showed no clear change over clean; the CIs include 0.
On this audio `saaras:v4` is 1.5 points lower than RNNT (0.8 to 2.3); `saarika:v2.5` vs RNNT
is not a clear difference (0.3 lower, −0.4 to 1.0). On top of the 8 kHz band limit, the codec
itself made no clear change for any of the six systems (0.0 to +0.2 points; every CI
includes 0). The simulation includes the G.711 mu-law codec, but not packet loss, jitter or
line noise, so real phone calls are likely worse.

The codec did not push any model off Devanagari
([script_counts.json](../runs/kathbath-hindi-telephony-g711/script_counts.json)): 299/300
outputs mostly Devanagari for whisper-small, 298/300 for whisper-medium and 300/300 for both
IndicConformer decoders and both Sarvam models.

## Limits of this demo set

- Read speech, not phone calls. The telephony runs simulate the line: an 8 kHz band limit,
  and in the G.711 run a mu-law encode and decode. No packet loss, jitter or line noise.
- The clips are from Kathbath's valid split. Kathbath is public: IndicConformer may have seen
  its train split (both are from AI4Bharat), and Sarvam may have trained on it too. Whisper's
  training datasets are not published.
- 20 speakers, Hindi only: no Hinglish code-switching, few digits or entities, so entity
  accuracy is "n/a".
- References are Kathbath reference transcripts, not hand-corrected.
- Every row set the language to Hindi. There is no auto-detect row to compare with.
- Open models ran on a laptop CPU (Whisper int8); latency on a server or GPU will differ.
- Sarvam is a hosted API: its latency includes network time, and results hold for the versions
  served on 2026-12-19.

These numbers say how Sarvam, IndicConformer and the Whisper sizes compare on read Hindi.
They do not say how any system will do on your call audio: run `tuner bench` on your own gold set for that.

## Reproduce

```bash
pip install -e ".[whisper,indic]"   # IndicConformer is gated: accept it on Hugging Face, set HF_TOKEN
# Sarvam needs SARVAM_API_KEY (paid API); without it the two Sarvam rows are skipped
tuner bench --config configs/bench.yaml
tuner report runs/kathbath-hindi-demo --format md
tuner report runs/kathbath-hindi-demo --format html
tuner script-counts runs/kathbath-hindi-demo   # only for runs made before bench wrote it

tuner bench --config configs/bench-telephony.yaml
tuner report runs/kathbath-hindi-telephony --format md
tuner compare runs/kathbath-hindi-demo runs/kathbath-hindi-telephony \
  --out runs/kathbath-hindi-telephony/compare_vs_clean.json

tuner bench --config configs/bench-telephony-g711.yaml
tuner report runs/kathbath-hindi-telephony-g711 --format md
tuner compare runs/kathbath-hindi-demo runs/kathbath-hindi-telephony-g711 \
  --out runs/kathbath-hindi-telephony-g711/compare_vs_clean.json
tuner compare runs/kathbath-hindi-telephony runs/kathbath-hindi-telephony-g711 \
  --out runs/kathbath-hindi-telephony-g711/compare_vs_telephony.json
```

The bench loads one model at a time and frees it before loading the next. Results are cached
in `data/cache/asr_cache.sqlite` (gitignored), so an interrupted run resumes where it stopped.
