# Results

**No benchmark numbers are published yet.** Numbers in this file come only from a run
committed under `runs/`, and there is none yet.

## Status of the first run (2026-12-13)

The first run of `configs/bench.yaml` on the Kathbath Hindi demo set (300 clips, 27.5 min,
20 speakers; see [demo-data.md](demo-data.md)) was stopped by the machine running low on
memory. Whisper-tiny had transcribed 246 of 300 clips; base and small had not started.
No `runs/` folder was written, so there is nothing to report.

The transcripts that were done are in the local cache (`data/cache/asr_cache.sqlite`,
gitignored), so running the same command again only transcribes what is missing:

```bash
pip install -e ".[whisper]"
tuner bench --config configs/bench.yaml        # resumes from the cache
tuner report runs/kathbath-hindi-demo --format md
tuner report runs/kathbath-hindi-demo --format html
```

Close other memory-heavy programs first. One file is transcribed at a time; whisper-small
int8 on CPU needs about 1 GB.

From a 10-clip smoke run (not committed, not a result): whisper-tiny and whisper-base
often answered in Roman script even with `language=hi`, which counts as nearly every
word wrong against Devanagari references. Whisper-small answered in Devanagari.
Whisper-small took about 6 s per 5 s clip with faster-whisper's default thread setting and
about half that with `cpu_threads: 6` (12 was slower). Two of the 10 clips took 54 s and
84 s. The likely cause, not confirmed, is faster-whisper re-decoding at higher temperatures
when its output looks unreliable.

## Systems in the config

| System | Status |
|---|---|
| whisper-tiny, whisper-base, whisper-small (faster-whisper, CPU, int8) | ready; run interrupted, see above |
| whisper-medium | not run: the plan was to add it only if small finished all 300 clips in under 40 min |
| AI4Bharat IndicConformer 600M | not run: the model repository is gated on Hugging Face and the token in use has not been granted access (HTTP 403). The adapter is built and tested with a fake model. |
| Deepgram nova-3, Google Chirp 3, Sarvam saaras:v4 | skipped: no API key. Adapters tested against synthetic fixture responses only. |

## Limits of this demo set, for when numbers exist

- Read speech, not phone calls: clean audio, no telephony codec.
- 20 speakers, Hindi only: no Hinglish code-switching, few digits or entities, so entity
  accuracy will be "n/a".
- References are Kathbath reference transcripts, not hand-corrected.
- Open models run on a laptop CPU; latency on a server or GPU will differ.
