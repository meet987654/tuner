# Results

Numbers in this file come only from runs committed under `runs/`. Each table names its run.

## Kathbath Hindi demo set, open models on CPU (2026-12-15)

Run: [`runs/kathbath-hindi-demo/`](../runs/kathbath-hindi-demo/) (full report:
[report.md](../runs/kathbath-hindi-demo/report.md), [report.html](../runs/kathbath-hindi-demo/report.html)).
300 clips, 27.5 min, 20 speakers; see [demo-data.md](demo-data.md). References are Kathbath
reference transcripts, not hand-corrected. 95% intervals are a paired bootstrap over
utterances (5000 resamples, seed 0).

Data: [Kathbath](https://huggingface.co/datasets/ai4bharat/Kathbath) by AI4Bharat
([paper](https://arxiv.org/abs/2208.11761)), credited per CC-BY-4.0 (the Hugging Face card);
the dataset paper lists CC0. Licence details in [demo-data.md](demo-data.md#licence).

| # | System | Language | WER norm % (95% CI) | WER raw % | CER norm % | Latency s/audio-min p50 / p95 | Outputs mostly Devanagari | Failures |
|---|---|---|---|---|---|---|---|---|
| 1 | whisper-large-v3-turbo | forced `hi` | 31.6 (29.6–33.7) | 33.5 | 10.5 | 218.97 / 336.90 | 299/300 | 0 |
| 2 | whisper-medium | forced `hi` | 39.6 (37.7–41.6) | 45.7 | 15.0 | 190.71 / 298.84 | 299/300 | 0 |
| 3 | whisper-small | forced `hi` | 52.7 (50.5–54.9) | 54.3 | 20.0 | 59.70 / 106.39 | 298/300 | 0 |
| 4 | whisper-tiny | forced `hi` | 99.0 (97.1–101.0) | 105.1 | 92.3 | 27.03 / 76.57 | 0/300 | 0 |
| 5 | whisper-base | forced `hi` | 99.1 (97.2–101.1) | 104.6 | 85.5 | 23.05 / 168.79 | 23/300 | 0 |

Read these numbers with care:

- Kathbath Hindi is read speech, not phone calls: 300 clips from 20 speakers.
- The references are Kathbath's own transcripts, not hand-corrected.
- There are no digits and no Hinglish, so entity accuracy is not measured.
- Every row forced the language to `hi`; none used auto-detect.
- Latency was measured on a laptop CPU. It can't be compared with GPU or hosted APIs.

All five are faster-whisper 1.2.1, int8, beam 5, 6 CPU threads, one file at a time on a
12-CPU Windows laptop. Every row passed `language="hi"` to Whisper: none of them used
auto-detect. Entity accuracy is "n/a" (the set has no entities) and cost is "n/a"
(self-hosted). "Outputs mostly Devanagari" counts outputs where more than half the letters
are Devanagari, over all 300 clips.

What the numbers say:

- **whisper-large-v3-turbo is clearly best**: 8.0 points lower normalized WER than
  whisper-medium (95% CI 6.5 to 9.5) and 21.1 lower than whisper-small (19.4 to 22.8).
- **Turbo is the most accurate but the slowest on CPU int8** (turbo keeps large-v3's encoder and cuts the decoder from 32 to 4 layers, per the [openai/whisper-large-v3-turbo model card](https://huggingface.co/openai/whisper-large-v3-turbo); on CPU the encoder dominates): p50 218.97
  s per audio minute, against 190.71 for medium and 59.70 for small.
- **whisper-medium is clearly second**: 13.0 points lower than whisper-small (11.3 to
  14.8), 59.3 lower than tiny (56.8 to 61.9) and 59.5 lower than base (56.8 to 62.0). It is
  about 3× slower than small on this CPU.
- **whisper-small is clearly third**: 46.3 points lower than tiny (43.6 to 49.0) and 46.4
  lower than base (43.7 to 49.1).
- **tiny vs base: no clear difference** (−0.1 points, −2.6 to 2.4). Every other pairwise gap
  in the report is clear (its 95% interval excludes zero).
- **tiny and base score around 99% because they mostly don't write Devanagari**, even with
  Hindi forced. Counted over all 300 outputs by dominant script
  ([script_counts.json](../runs/kathbath-hindi-demo/script_counts.json)):

  | System | Devanagari | Latin | Urdu script | Other / empty |
  |---|---|---|---|---|
  | whisper-large-v3-turbo | 299 | 1 | 0 | 0 |
  | whisper-medium | 299 | 1 | 0 | 0 |
  | whisper-small | 298 | 2 | 0 | 0 |
  | whisper-tiny | 0 | 296 | 0 | 4 |
  | whisper-base | 23 | 186 | 90 | 1 |

  tiny writes Latin script (Roman-script Hindi or English); base writes Latin or Urdu
  script. A non-Devanagari word always counts as wrong against a Devanagari reference, so
  their WER can't tell the wrong script apart from wrong words.
- WER can pass 100% because repeated or invented words count as insertions.
- Latency is wall-clock seconds per minute of audio on this laptop. It is not a server or
  GPU figure.

Not in this table:

| System | Why |
|---|---|
| Deepgram nova-3, Google Chirp 3, Sarvam saaras:v4 | skipped: no API key. Adapters tested against synthetic fixture responses only. |
| AI4Bharat IndicConformer 600M | not run: the model repository is gated on Hugging Face and the token in use has not been granted access (HTTP 403). The adapter is built and tested with a fake model. |

## Telephony: the same clips through an 8 kHz band limit (2026-12-16)

Run: [`runs/kathbath-hindi-telephony/`](../runs/kathbath-hindi-telephony/) (full report:
[report.md](../runs/kathbath-hindi-telephony/report.md)). Each clip was resampled to 8 kHz
mono and back to 16 kHz before transcription, so nothing above 4 kHz reached the model.
Same 300 clips, same references, same model settings as the clean run.

Clean vs telephony, from
[compare_vs_clean.md](../runs/kathbath-hindi-telephony/compare_vs_clean.md) (`tuner compare`).
Clips are matched by id; the 95% interval is a paired bootstrap over clips (5000 resamples,
seed 0), each resample drawing the same clips for both runs.

| System | Clips | Clean WER norm % | Telephony WER norm % | Change, points | 95% CI of paired difference | Excludes 0 | Resamples where telephony is worse |
|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 52.7 | 54.5 | +1.8 | +0.5 to +3.0 | yes | 99.6% |
| whisper-medium | 300 | 39.6 | 40.9 | +1.3 | +0.2 to +2.4 | yes | 98.8% |

An 8 kHz band limit alone raised WER by 1.3–1.8 points (small and medium; paired 95% CIs exclude 0). This simulation has no codec compression, packet loss or line noise, so real phone calls are likely worse.

The band limit did not push either model off Devanagari: 299/300 outputs were mostly
Devanagari for both ([script_counts.json](../runs/kathbath-hindi-telephony/script_counts.json)).
Only small and medium were run on telephony audio.

## Limits of this demo set

- Read speech, not phone calls: clean audio, no telephony codec. The telephony run adds
  only an 8 kHz band limit.
- 20 speakers, Hindi only: no Hinglish code-switching, few digits or entities, so entity
  accuracy is "n/a".
- References are Kathbath reference transcripts, not hand-corrected.
- Every Whisper row forced `language=hi`. There is no auto-detect row to compare with.
- Open models ran on a laptop CPU (int8); latency on a server or GPU will differ.

These numbers say how Whisper sizes compare on clean read Hindi. They do not say how any
system will do on your call audio: run `tuner bench` on your own gold set for that.

## Reproduce

```bash
pip install -e ".[whisper]"
tuner bench --config configs/bench.yaml
tuner report runs/kathbath-hindi-demo --format md
tuner report runs/kathbath-hindi-demo --format html
tuner script-counts runs/kathbath-hindi-demo   # only for runs made before bench wrote it

tuner bench --config configs/bench-telephony.yaml
tuner report runs/kathbath-hindi-telephony --format md
tuner compare runs/kathbath-hindi-demo runs/kathbath-hindi-telephony \
  --out runs/kathbath-hindi-telephony/compare_vs_clean.json
```

The bench loads one model at a time and frees it before loading the next. Results are cached
in `data/cache/asr_cache.sqlite` (gitignored), so an interrupted run resumes where it stopped.
