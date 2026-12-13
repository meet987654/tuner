# Shadow routing

Before switching vendors, run the new one beside the current one on live traffic. The
caller only ever gets the current (primary) system's result; the candidate runs in the
background and both outputs are logged for comparison.

```
pip install -e ".[shadow,whisper]"
tuner shadow serve --config configs/shadow.yaml          # listens on 127.0.0.1:8000
curl --data-binary @call.wav http://127.0.0.1:8000/transcribe
tuner shadow report --db data/shadow/shadow.sqlite        # agreement, latency, diffs
```

## How it works

- `POST /transcribe` takes the raw audio file as the request body. The primary
  transcribes it and the response (`request_id`, `system`, `text`, `latency_s`) is
  returned as soon as the primary is done.
- The audio is then queued on a background thread pool for the candidate. The caller
  never waits for it and never sees its output. If the candidate fails, the error is
  logged; the caller is unaffected.
- If the candidate falls behind by more than `max_pending` requests, new requests are
  served but not shadowed, so a slow candidate cannot use unbounded memory. `/health`
  reports `shadowed`, `candidate_errors` and `dropped`.
- If the primary fails the caller gets HTTP 502 and the candidate is not run.

## What is logged

One SQLite row per shadowed request: audio SHA-256 and duration, both transcripts, both
latencies, the candidate's error if any, whether the two agree after the Indian
normalizer (`agree`), the word edits between them, and a word diff in the form
`[-primary words-] {+candidate words+}`.

The log holds transcripts of live calls. Keep it under `data/` (gitignored); never commit it.

## Reading the report

Agreement is measured against the primary's output, not a reference transcript. It tells
you how much callers' results would change if you switched, not which system is right.
To learn which is right, add disagreeing calls to the gold set and run `tuner bench`.

## Tested

`tests/test_shadow.py` runs the app with fake adapters. One test blocks the candidate on
an event and checks that the caller already has its response, without the candidate's
text, while the candidate is still blocked. Another gives the candidate a 3 s delay and
checks that three calls finish in under 2 s.
