# Results

Numbers in this file come only from runs committed under `runs/`. Each table names its run.

## Kathbath Hindi demo set, open models on CPU (2026-12-14)

Run: [`runs/kathbath-hindi-demo/`](../runs/kathbath-hindi-demo/) (full report:
[report.md](../runs/kathbath-hindi-demo/report.md), [report.html](../runs/kathbath-hindi-demo/report.html)).
300 clips, 27.5 min, 20 speakers; see [demo-data.md](demo-data.md). References are Kathbath
reference transcripts, not hand-corrected. 95% intervals are a paired bootstrap over
utterances (5000 resamples, seed 0).

| # | System | Language | WER norm % (95% CI) | WER raw % | CER norm % | Latency s/audio-min p50 / p95 | Outputs mostly Devanagari | Failures |
|---|---|---|---|---|---|---|---|---|
| 1 | whisper-small | forced `hi` | 52.7 (50.5–54.9) | 54.3 | 20.0 | 59.70 / 106.39 | 298/300 | 0 |
| 2 | whisper-tiny | forced `hi` | 99.0 (97.1–101.0) | 105.1 | 92.3 | 27.03 / 76.57 | 0/300 | 0 |
| 3 | whisper-base | forced `hi` | 99.1 (97.2–101.1) | 104.6 | 85.5 | 23.05 / 168.79 | 23/300 | 0 |

All three are faster-whisper 1.2.1, int8, beam 5, 6 CPU threads, one file at a time on a
12-CPU Windows laptop. Every row passed `language="hi"` to Whisper: none of them used
auto-detect. Entity accuracy is "n/a" (the set has no entities) and cost is "n/a"
(self-hosted). "Outputs mostly Devanagari" counts outputs where more than half the letters
are Devanagari, over all 300 clips.

What the numbers say:

- **whisper-small is clearly best**: 46.3 points lower normalized WER than tiny
  (95% CI 43.6 to 49.0) and 46.4 lower than base (43.7 to 49.1).
- **tiny and base are no different from each other** (−0.1 points, −2.6 to 2.4), and both
  are near 100% WER. Their outputs are almost never in Devanagari (tiny 0 of 300, base 23
  of 300) even though Hindi was forced: they write Roman-script Hindi or English, or loop
  on one word. A Roman-script word always counts as wrong against a Devanagari
  reference, so their WER can't tell the wrong script apart from wrong words. whisper-small writes
  Devanagari for 298 of 300.
- WER can pass 100% because repeated or invented words count as insertions.
- Latency is wall-clock seconds per minute of audio on this laptop. It is not a server or
  GPU figure.

Not in this table:

| System | Why |
|---|---|
| Deepgram nova-3, Google Chirp 3, Sarvam saaras:v4 | skipped: no API key. Adapters tested against synthetic fixture responses only. |
| AI4Bharat IndicConformer 600M | not run: the model repository is gated on Hugging Face and the token in use has not been granted access (HTTP 403). The adapter is built and tested with a fake model. |
| whisper-medium | not run in this pass. whisper-small took 31.5 min of transcription for the 300 clips, under the 40 min bar set for trying medium, so it is a candidate for the next run. |

## Limits of this demo set

- Read speech, not phone calls: clean audio, no telephony codec.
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
```

The bench loads one model at a time and frees it before loading the next. Results are cached
in `data/cache/asr_cache.sqlite` (gitignored), so an interrupted run resumes where it stopped.
