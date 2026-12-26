# Adapters

One file per system in `tuner/adapters/`, all implementing `ASRAdapter` from
`tuner/adapters/base.py`. An adapter returns the text, wall-clock latency and an
estimated cost. Keys come from environment variables only. A system whose key or package
is missing is skipped by `tuner bench` with a line like `deepgram-nova-3: skipped: no API
key (set DEEPGRAM_API_KEY)`.

| Kind | System | Needs | Price used (checked) |
|---|---|---|---|
| `deepgram` | Deepgram pre-recorded `/v1/listen`, default `nova-3`, `language=hi` | `DEEPGRAM_API_KEY` | $0.0048/min, Nova-3 monolingual pay-as-you-go ([pricing](https://deepgram.com/pricing), 2026-12-13) |
| `google` | Google Speech-to-Text v2 `recognize`, default `chirp_3`, `hi-IN`, location `us` | `GOOGLE_ACCESS_TOKEN` (e.g. `gcloud auth print-access-token`) and `GOOGLE_CLOUD_PROJECT` | $0.016/min, V2 standard, first 500k min ([pricing](https://cloud.google.com/speech-to-text/pricing), 2026-12-13) |
| `sarvam` | Sarvam `/speech-to-text`, default `saaras:v4`, mode `transcribe`, `hi-IN` | `SARVAM_API_KEY` | none: the per-unit pricing on sarvam.ai was unclear, so cost shows "n/a" |
| `elevenlabs` | ElevenLabs `/v1/speech-to-text`, default `scribe_v3`, `language_code: hin` | `ELEVENLABS_API_KEY` | $0.20/hour ([pricing](https://elevenlabs.io/pricing/api), 2026-12-26) |
| `cartesia` | Cartesia batch `/stt`, default `ink-whisper`, `language: hi` | `CARTESIA_API_KEY` | none: billed in plan credits (1 per 2 s of audio, [pricing](https://docs.cartesia.ai/pricing), 2026-12-26), so cost shows "n/a" |
| `faster_whisper` | Whisper via faster-whisper on CPU | `pip install -e ".[whisper]"` | self-hosted |
| `indicconformer` | AI4Bharat `indic-conformer-600m-multilingual` | `pip install -e ".[indic]"`, accepted model gate on Hugging Face, `HF_TOKEN` | self-hosted |

Notes:

- Sarvam lists Saarika under deprecated models and recommends `saaras:v4` with
  `mode="transcribe"` for transcription. Set `model: "saarika:v2.5"` in the config to
  benchmark Saarika instead. `mode` is sent for Saaras models only; for Saaras it must be
  one of `transcribe`, `translate`, `verbatim`, `translit` or `codemix` (use `codemix` to
  try Sarvam's Hinglish output). Setting `mode` on a Saarika model is a config error.
- The Sarvam REST endpoint is for clips under 30 s. A longer clip fails before upload and
  is counted as a failure for that utterance.
- Google Chirp 3 `recognize` takes audio under one minute.
- ElevenLabs: `language_code: hin`. Audio-event tags are off; no keyterms,
  `secondary_language_codes` or `numbers_format` are sent.
- Cartesia: the batch endpoint takes `ink-whisper` only. The newer `ink-2` and `ink-preview`
  stream over WebSocket and are not covered. `language` defaults to `en` on their side, so
  `hi` is always sent.
- IndicConformer loads with `trust_remote_code=True`, which runs code from its model
  repository. Review it before use.
- Prices change. Every run records the price, its source and the date it was checked in
  `scores.json`.

## Tests

No test calls a live API; `tests/conftest.py` blocks every non-loopback connection.
Hosted adapters are tested against `tests/fixtures/vendors/*.json`. These are
**synthetic** responses, written by hand in each vendor's documented shape, because no
keys were available. Replace them with recorded responses once keys exist.
