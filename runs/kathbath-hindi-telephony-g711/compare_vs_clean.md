Run A: `runs/kathbath-hindi-demo`. Run B: `runs/kathbath-hindi-telephony-g711`. Normalized WER.

| System | Clips | WER A % | WER B % | Change, points | 95% CI of paired difference | Excludes 0 | Resamples where B is worse |
|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 52.7 | 54.7 | +2.0 | +0.9 to +3.1 | yes | 100.0% |
| whisper-medium | 300 | 39.6 | 41.1 | +1.5 | +0.4 to +2.6 | yes | 99.8% |
| indicconformer-ctc | 300 | 9.0 | 9.0 | -0.0 | -0.4 to +0.4 | no | 40.9% |
| indicconformer-rnnt | 300 | 8.6 | 8.6 | +0.0 | -0.4 to +0.4 | no | 53.1% |
| sarvam-saaras-v4 | 300 | 7.1 | 7.1 | -0.0 | -0.4 to +0.4 | no | 47.1% |
| sarvam-saarika-v2.5 | 300 | 8.0 | 8.3 | +0.3 | -0.1 to +0.7 | no | 89.8% |

Clips matched by id. Paired bootstrap over clips (5000 resamples, seed 0, 95%): each resample draws the same clips for both runs. change = B - A in percentage points; b_worse_share = share of resamples where B's corpus WER is higher.
- Not compared, only in run A: whisper-base, whisper-large-v3-turbo, whisper-tiny.
