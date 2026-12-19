Run A: `runs/kathbath-hindi-telephony`. Run B: `runs/kathbath-hindi-telephony-g711`. Normalized WER.

| System | Clips | WER A % | WER B % | Change, points | 95% CI of paired difference | Excludes 0 | Resamples where B is worse |
|---|---|---|---|---|---|---|---|
| whisper-small | 300 | 54.5 | 54.7 | +0.2 | -0.6 to +1.1 | no | 68.0% |
| whisper-medium | 300 | 40.9 | 41.1 | +0.2 | -0.7 to +1.1 | no | 65.6% |
| indicconformer-ctc | 300 | 8.9 | 9.0 | +0.1 | -0.1 to +0.3 | no | 80.4% |
| indicconformer-rnnt | 300 | 8.5 | 8.6 | +0.1 | -0.1 to +0.3 | no | 75.3% |
| sarvam-saaras-v4 | 300 | 7.1 | 7.1 | -0.0 | -0.1 to +0.1 | no | 38.8% |
| sarvam-saarika-v2.5 | 300 | 8.2 | 8.3 | +0.1 | -0.1 to +0.2 | no | 72.2% |

Clips matched by id. Paired bootstrap over clips (5000 resamples, seed 0, 95%): each resample draws the same clips for both runs. change = B - A in percentage points; b_worse_share = share of resamples where B's corpus WER is higher.
