# Night report, 2026-12-13/14

## Summary

- **P2 (normalizer and scorer): done.** Pushed, CI green on 3.11 and 3.12.
- **P3 code: done.** That covers the adapter interface, 5 adapters, the SQLite cache,
  `tuner bench` and `tuner report`. Pushed, CI green.
- **P3 benchmark numbers: not done.** The full run was stopped because the machine ran
  low on memory. Whisper-tiny had done 246 of 300 clips. Nothing was written to `runs/`,
  so there is **no benchmark table**: no numbers were invented and none are in any doc.
- **P5 (shadow proxy): done.** Fake adapters only. Pushed, CI green.
- **P4: not started** (it needs a GPU), as instructed.

## Commits and CI

| Commit | What | CI |
|---|---|---|
| 30e789a | Demo fetch spread across both Hindi Kathbath shards (300 clips, 20 speakers) | covered by the P2 run below |
| 023a090 | Demo data counts for the 20-speaker set | covered by the P2 run below |
| dd278af | 95 golden normalizer tests, written first | covered by the P2 run below |
| daae4dc | Indian normalizer | covered by the P2 run below |
| aa95e0c | अरब is not a number word | covered by the P2 run below |
| 4f1e9f1 | Scorer: raw and normalized WER/CER, entity accuracy, paired bootstrap | covered by the P2 run below |
| 6afd9d2 | docs/scoring.md | covered by the P2 run below |
| 5a2158c | README status P2 | [green](https://github.com/meet987654/tuner/actions/runs/49167596536) |
| 5c09864 | Adapter interface and 5 adapters | covered by the next run |
| ffb4a0f | `tuner bench`, `tuner report`, SQLite cache | [green](https://github.com/meet987654/tuner/actions/runs/49169697676) |
| c520a7d | Shadow proxy and `tuner shadow report` | covered by the next run |
| 210bb29 | Docs: adapters, results status, README | [green](https://github.com/meet987654/tuner/actions/runs/49171047881) |

The commit that adds this report comes after these. Its CI link is in the final
message of the session, not here.

## Benchmark table

There isn't one. See [results.md](results.md). The bench run was stopped by the system
for low memory while it was running in the background. The rules I was running under
say not to restart a job stopped this way on my own, so I didn't.

What exists:

- 246 whisper-tiny transcripts in the local cache (`data/cache/asr_cache.sqlite`,
  gitignored). A rerun uses them.
- A 10-clip smoke run. It wasn't committed and isn't a result. It showed the pipeline
  works end to end. It also showed whisper-tiny and whisper-base often answer in Roman
  script for Hindi audio even with `language=hi`, while whisper-small answers in Devanagari.

## Decisions I made

1. **Demo set.** HF_TOKEN worked. I re-fetched 300 clips across both Hindi Kathbath
   valid shards: 8 row groups, round-robin, 20 speakers, 27.5 min, about 140 MB.
2. **Reference wording.** "Kathbath reference transcripts, not hand-corrected"
   everywhere: config, run.json and docs.
3. **Sarvam model.** Sarvam's docs list Saarika under deprecated models and say to use
   `saaras:v4` with `mode="transcribe"`. The adapter defaults to that. Saarika is one
   config line away.
4. **Prices.** Deepgram is $0.0048/min (Nova-3 monolingual, pay as you go) and Google is
   $0.016/min (V2 standard). Both were checked on the vendors' pricing pages on
   2026-12-13. Sarvam has no price, because its pricing page's units were unclear, so
   its cost shows "n/a" rather than a guess.
5. **Google auth.** The v2 API needs OAuth, so the adapter reads `GOOGLE_ACCESS_TOKEN`
   and `GOOGLE_CLOUD_PROJECT`.
6. **Hosted adapters** use the standard-library `urllib` behind an injectable transport,
   which adds no new HTTP dependency. Tests replace the transport with fixtures.
7. **Fixtures are synthetic.** They were written by hand in each vendor's documented
   shape, because there were no keys to record from. The fixture README says so.
8. **Network guard.** `tests/conftest.py` blocks every non-loopback connection in all
   tests. Loopback stays open because asyncio on Windows needs it.
9. **faster-whisper input.** Audio is passed as a 16 kHz array, not a file path. The
   installed PyAV version breaks faster-whisper 1.2.1's own decoder.
10. **CPU threads.** I set `cpu_threads: 6` after a quick test: 6 threads ran in about
    half the time of the default, and 12 was slower. The thread count is part of the
    cache version, so latencies from different settings never mix.
11. **Cache.** The key is (system name, audio SHA-256). A cached result is used only
    when the stored version string matches, so changing model options re-runs that system.
12. **Failed transcriptions** count as empty output (all deletions) and are reported per
    system. They don't stop the run.
13. **Latency** is reported as wall-clock seconds per minute of audio, p50 and p95, one
    file at a time.
14. **HTML report** is plain and functional: system font, light and dark. It isn't brand
    work, so the brand skill wasn't used.
15. **Shadow proxy.**
    - The candidate runs on our own `ThreadPoolExecutor`, not FastAPI `BackgroundTasks`,
      so the response never waits for it.
    - The queue is bounded (`max_pending`, default 100). Past that, requests are served
      but not shadowed, and the drops are counted in `/health`.
    - If the primary fails, the caller gets a 502 and the candidate is not run.
    - Agreement means equal word sequences after the normalizer, compared with the
      primary's output, not a reference.
16. **New dependencies.**
    - Core: `pyyaml`.
    - Extras: `whisper` (faster-whisper), `indic` (transformers, torch, torchaudio) and
      `shadow` (fastapi, uvicorn).
    - Dev also gets fastapi and httpx, so the shadow tests run in CI.

## Skipped, and why

- **P3 benchmark numbers.** The run was stopped for low memory (see above).
- **whisper-medium.** The rule was to run it only if small finished in under 40 minutes,
  and small never ran.
- **IndicConformer.**
  - `ai4bharat/indic-conformer-600m-multilingual` is gated. The token gets HTTP 403 on
    its files, which means the gate hasn't been accepted for this account.
  - Accepting it is an account action I couldn't take overnight.
  - Using an ungated third-party copy would get around the gate, so I didn't.
  - The repository is 2.56 GB, under the 3 GB limit.
  - The adapter is built and tested with a fake model. This took about 5 minutes, not 30.
- **Hosted vendors.** No keys, as agreed. They are skipped in bench with "skipped: no
  API key".
- **P4.** Needs a GPU, as instructed.

## Not verified

- No hosted adapter has made a real call. The request shapes follow the vendors' docs,
  and the response fixtures are synthetic. The Google request (`autoDecodingConfig`,
  `chirp_3` in location `us`) and Sarvam's multipart field names are the parts most
  likely to need a tweak.
- The IndicConformer adapter has never loaded the real model.
- The full benchmark has never completed, so `tuner report` has only rendered the
  10-clip smoke run and test fixtures.
- `tuner shadow serve` hasn't been run against a live uvicorn server. The app is fully
  tested through FastAPI's TestClient, and the `serve` command itself has no test.
- Whisper's slow outliers (54 s and 84 s on 10 clips) are probably temperature-fallback
  re-decoding. I haven't confirmed that.

## Your next step

Close memory-heavy programs, then run:

```powershell
cd C:\Users\meetp\OneDrive\Desktop\Projects\tuner
.venv\Scripts\tuner bench --config configs\bench.yaml
.venv\Scripts\tuner report runs\kathbath-hindi-demo --format md
.venv\Scripts\tuner report runs\kathbath-hindi-demo --format html
```

The bench resumes from the cache. Expect roughly 1–1.5 hours on CPU for the remaining
tiny clips plus base and small; this is an estimate from the smoke run. If small's total
time is under 40 minutes, add a `whisper-medium` system to `configs/bench.yaml` and run
again. The cache skips everything already done.

Then commit `runs/kathbath-hindi-demo/` (run.json, scores.json, utterances.jsonl,
worst.json and the reports). Copy the ranking table from `report.md` into
`docs/results.md` and the README, keeping the limits listed there.

To include IndicConformer, accept the model's conditions on its Hugging Face page and
`pip install -e ".[indic]"`. Then add this to `configs/bench.yaml`:

```yaml
- name: indicconformer-600m
  adapter: indicconformer
  options: {language: hi, decoding: ctc}
```
