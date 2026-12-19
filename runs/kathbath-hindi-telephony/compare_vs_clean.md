Run A: `runs/kathbath-hindi-demo`. Run B: `runs/kathbath-hindi-telephony`. Normalized WER.

| System | Clips | WER A % | WER B % | Change, points | 95% CI of paired difference | Excludes 0 | Resamples where B is worse |
|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 52.7 | 54.5 | +1.8 | +0.5 to +3.0 | yes | 99.6% |
| whisper-medium | 300 | 39.6 | 40.9 | +1.3 | +0.2 to +2.4 | yes | 98.8% |
| indicconformer-ctc | 300 | 9.0 | 8.9 | -0.1 | -0.5 to +0.3 | no | 24.3% |
| indicconformer-rnnt | 300 | 8.6 | 8.5 | -0.1 | -0.5 to +0.3 | no | 35.7% |
| sarvam-saaras-v4 | 300 | 7.1 | 7.1 | -0.0 | -0.4 to +0.4 | no | 47.0% |
| sarvam-saarika-v2.5 | 300 | 8.0 | 8.2 | +0.2 | -0.2 to +0.6 | no | 85.0% |

Clips matched by id. Paired bootstrap over clips (5000 resamples, seed 0, 95%): each resample draws the same clips for both runs. change = B - A in percentage points; b_worse_share = share of resamples where B's corpus WER is higher.
- Not compared, only in run A: whisper-base, whisper-large-v3-turbo, whisper-tiny.
