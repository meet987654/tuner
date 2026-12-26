# Hinglish and numbers: benchmark summary (includes elevenlabs.io results)

One speaker reading 60 made-up lines; 59 are scored. These are not phone calls, and the set is
small. It contains counts, percentages, intervals and settings only.

**HUMAN-JUDGED\*** = strict passes plus the author's Yes answers. It is not blind. It covers
the main score only. The first set of answers was judged by the author with AI assistance.
The 15 answers added for Cartesia were judged by the author without AI suggestions, and the
author knew they were Cartesia's. ElevenLabs had no main-score answer to judge. One of the 15
was changed from Yes to No after a digit check (line 26, a digit is missing). Some remaining
Yes answers have heavily misspelled number words.

## Settings

- Main score: 42 items (15 amounts, 10 phone numbers, 9 PIN codes, 8 IDs).
- Conditions: clean, and G.711 telephony made from the same recordings.
- Scoring: hinglish-numbers profile, rules frozen (docs/scoring.md). No WER or CER.
- Intervals: 95% Wilson for one system; paired bootstrap over clips for differences,
  5000 resamples, seed 0.
- Whisper: faster-whisper, int8, beam 5, language hi, 6 CPU threads.
- IndicConformer 600M: language hi, CTC and RNNT decoding, pinned revision.
- Sarvam: saaras:v4, mode transcribe, hi-IN. saarika:v2.5 was not run.
- ElevenLabs: scribe_v3, batch, language_code hin, audio-event tags off, no keyterms.
- Cartesia: ink-whisper, batch, language hi, API version 2026-08-14. Its streaming-only
  models were not run.
- ElevenLabs and Cartesia were run a day after the other five systems, on the same clips,
  with the same rules and answer key.

| System | Version |
|---|---|
| whisper-large-v3-turbo | faster-whisper 1.2.1 model=large-v3-turbo compute=int8 beam=5 language=hi cpu_threads=6 |
| whisper-medium | faster-whisper 1.2.1 model=medium compute=int8 beam=5 language=hi cpu_threads=6 |
| indicconformer-ctc | indicconformer ai4bharat/indic-conformer-600m-multilingual@2a77d305038dfc502fd9464e7d028b90381976cb decoding=ctc language=hi |
| indicconformer-rnnt | indicconformer ai4bharat/indic-conformer-600m-multilingual@2a77d305038dfc502fd9464e7d028b90381976cb decoding=rnnt language=hi |
| sarvam-saaras-v4 | sarvam saaras:v4 mode=transcribe language=hi-IN |
| elevenlabs-scribe_v3 | elevenlabs scribe_v3 language_code=hin tag_audio_events=false |
| cartesia-ink-whisper | cartesia ink-whisper language=hi api=2026-08-14 |

## Changes after the first scoring run

1. Line 59: the key was wrong and was fixed (amount 25000 to 50000). The line was rechecked
   because all five systems tested then disagreed with the key.
2. Line 20: its phone number was dropped from the main score for every system, condition and
   score, because the speaker could not confirm from the recording what was said.
3. The author's Yes/No answers were revised **after seeing the scores**. Five answers went from
   Yes to No: line 9 (two answers, the scale word of an amount is missing), line 11 (one, a
   different number is written), line 30 (one, an extra digit), line 55 (one, wrong ID letters).
4. Five known limits of the scorer were added to docs/scoring.md. No scoring rule changed.

Changes made before the first scoring run: one amount tag removed from line 9 (not a real
amount), and a name corrected on line 43. Line 45 was rechecked afterwards and left unchanged.

## Reading the tables

- A difference of 0.0 (0.0 to 0.0) means two systems passed exactly the same items. It does not
  show that they are equally good.
- The scorer limits mostly lower STRICT and SOUND-ALIKE for systems that write numbers as words.

## Main score, clean

| System | STRICT | SOUND-ALIKE | HUMAN-JUDGED* |
|---|---|---|---|
| ElevenLabs scribe_v3 | 42/42 = 100.0 (91.6–100.0) | 42/42 = 100.0 (91.6–100.0) | 42/42 = 100.0 (91.6–100.0) |
| Sarvam | 41/42 = 97.6 (87.7–99.6) | 41/42 = 97.6 (87.7–99.6) | 41/42 = 97.6 (87.7–99.6) |
| RNNT | 36/42 = 85.7 (72.2–93.3) | 36/42 = 85.7 (72.2–93.3) | 42/42 = 100.0 (91.6–100.0) |
| CTC | 29/42 = 69.0 (54.0–80.9) | 30/42 = 71.4 (56.4–82.8) | 42/42 = 100.0 (91.6–100.0) |
| Medium | 32/42 = 76.2 (61.5–86.5) | 32/42 = 76.2 (61.5–86.5) | 38/42 = 90.5 (77.9–96.2) |
| Cartesia ink-whisper | 30/42 = 71.4 (56.4–82.8) | 32/42 = 76.2 (61.5–86.5) | 36/42 = 85.7 (72.2–93.3) |
| Turbo | 26/42 = 61.9 (46.8–75.0) | 29/42 = 69.0 (54.0–80.9) | 33/42 = 78.6 (64.1–88.3) |

## By type, clean (hits: strict / sound-alike / human*)

| System | Amounts | Phones | PINs | IDs |
|---|---|---|---|---|
| ElevenLabs scribe_v3 | 15 / 15 / 15 of 15 | 10 / 10 / 10 of 10 | 9 / 9 / 9 of 9 | 8 / 8 / 8 of 8 |
| Sarvam | 15 / 15 / 15 of 15 | 10 / 10 / 10 of 10 | 9 / 9 / 9 of 9 | 7 / 7 / 7 of 8 |
| RNNT | 12 / 12 / 15 of 15 | 7 / 7 / 10 of 10 | 9 / 9 / 9 of 9 | 8 / 8 / 8 of 8 |
| CTC | 13 / 14 / 15 of 15 | 3 / 3 / 10 of 10 | 6 / 6 / 9 of 9 | 7 / 7 / 8 of 8 |
| Medium | 10 / 10 / 14 of 15 | 8 / 8 / 10 of 10 | 8 / 8 / 8 of 9 | 6 / 6 / 6 of 8 |
| Cartesia ink-whisper | 7 / 9 / 13 of 15 | 8 / 8 / 8 of 10 | 7 / 7 / 7 of 9 | 8 / 8 / 8 of 8 |
| Turbo | 5 / 8 / 11 of 15 | 7 / 7 / 7 of 10 | 7 / 7 / 8 of 9 | 7 / 7 / 7 of 8 |

## By type with 95% CI, clean

| System | Mode | Amounts | Phones | PINs | IDs |
|---|---|---|---|---|---|
| ElevenLabs scribe_v3 | STRICT | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| ElevenLabs scribe_v3 | SOUND-ALIKE | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| ElevenLabs scribe_v3 | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| Sarvam | STRICT | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 7/8 = 87.5 (52.9–97.8) |
| Sarvam | SOUND-ALIKE | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 7/8 = 87.5 (52.9–97.8) |
| Sarvam | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 7/8 = 87.5 (52.9–97.8) |
| RNNT | STRICT | 12/15 = 80.0 (54.8–93.0) | 7/10 = 70.0 (39.7–89.2) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| RNNT | SOUND-ALIKE | 12/15 = 80.0 (54.8–93.0) | 7/10 = 70.0 (39.7–89.2) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| RNNT | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| CTC | STRICT | 13/15 = 86.7 (62.1–96.3) | 3/10 = 30.0 (10.8–60.3) | 6/9 = 66.7 (35.4–87.9) | 7/8 = 87.5 (52.9–97.8) |
| CTC | SOUND-ALIKE | 14/15 = 93.3 (70.2–98.8) | 3/10 = 30.0 (10.8–60.3) | 6/9 = 66.7 (35.4–87.9) | 7/8 = 87.5 (52.9–97.8) |
| CTC | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| Medium | STRICT | 10/15 = 66.7 (41.7–84.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 6/8 = 75.0 (40.9–92.9) |
| Medium | SOUND-ALIKE | 10/15 = 66.7 (41.7–84.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 6/8 = 75.0 (40.9–92.9) |
| Medium | HUMAN-JUDGED* | 14/15 = 93.3 (70.2–98.8) | 10/10 = 100.0 (72.2–100.0) | 8/9 = 88.9 (56.5–98.0) | 6/8 = 75.0 (40.9–92.9) |
| Cartesia ink-whisper | STRICT | 7/15 = 46.7 (24.8–69.9) | 8/10 = 80.0 (49.0–94.3) | 7/9 = 77.8 (45.3–93.7) | 8/8 = 100.0 (67.6–100.0) |
| Cartesia ink-whisper | SOUND-ALIKE | 9/15 = 60.0 (35.7–80.2) | 8/10 = 80.0 (49.0–94.3) | 7/9 = 77.8 (45.3–93.7) | 8/8 = 100.0 (67.6–100.0) |
| Cartesia ink-whisper | HUMAN-JUDGED* | 13/15 = 86.7 (62.1–96.3) | 8/10 = 80.0 (49.0–94.3) | 7/9 = 77.8 (45.3–93.7) | 8/8 = 100.0 (67.6–100.0) |
| Turbo | STRICT | 5/15 = 33.3 (15.2–58.3) | 7/10 = 70.0 (39.7–89.2) | 7/9 = 77.8 (45.3–93.7) | 7/8 = 87.5 (52.9–97.8) |
| Turbo | SOUND-ALIKE | 8/15 = 53.3 (30.1–75.2) | 7/10 = 70.0 (39.7–89.2) | 7/9 = 77.8 (45.3–93.7) | 7/8 = 87.5 (52.9–97.8) |
| Turbo | HUMAN-JUDGED* | 11/15 = 73.3 (48.0–89.1) | 7/10 = 70.0 (39.7–89.2) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |

## Dates and names, clean (never in the main score; not judged)

| System | Dates strict / sound-alike | Names strict / sound-alike |
|---|---|---|
| ElevenLabs scribe_v3 | 16/16 = 100.0 (80.6–100.0) / 16/16 = 100.0 (80.6–100.0) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| Sarvam | 15/16 = 93.8 (71.7–98.9) / 15/16 = 93.8 (71.7–98.9) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| RNNT | 14/16 = 87.5 (64.0–96.5) / 14/16 = 87.5 (64.0–96.5) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| CTC | 11/16 = 68.8 (44.4–85.8) / 11/16 = 68.8 (44.4–85.8) | 12/17 = 70.6 (46.9–86.7) / 12/17 = 70.6 (46.9–86.7) |
| Medium | 7/16 = 43.8 (23.1–66.8) / 7/16 = 43.8 (23.1–66.8) | 8/17 = 47.1 (26.2–69.0) / 8/17 = 47.1 (26.2–69.0) |
| Cartesia ink-whisper | 8/16 = 50.0 (28.0–72.0) / 8/16 = 50.0 (28.0–72.0) | 10/17 = 58.8 (36.0–78.4) / 10/17 = 58.8 (36.0–78.4) |
| Turbo | 8/16 = 50.0 (28.0–72.0) / 8/16 = 50.0 (28.0–72.0) | 8/17 = 47.1 (26.2–69.0) / 8/17 = 47.1 (26.2–69.0) |

## Paired differences between systems, clean, points (✔ = interval excludes zero)

| Pair | STRICT | SOUND-ALIKE | HUMAN-JUDGED* |
|---|---|---|---|
| ElevenLabs scribe_v3 − Sarvam | +2.4 (+0.0 to +7.9) | +2.4 (+0.0 to +7.9) | +2.4 (+0.0 to +7.9) |
| ElevenLabs scribe_v3 − RNNT | +14.3 (+4.8 to +24.4) ✔ | +14.3 (+4.8 to +24.4) ✔ | +0.0 (+0.0 to +0.0) |
| ElevenLabs scribe_v3 − CTC | +31.0 (+16.7 to +45.5) ✔ | +28.6 (+14.6 to +43.6) ✔ | +0.0 (+0.0 to +0.0) |
| ElevenLabs scribe_v3 − Medium | +23.8 (+11.9 to +37.5) ✔ | +23.8 (+11.9 to +37.5) ✔ | +9.5 (+2.2 to +19.0) ✔ |
| ElevenLabs scribe_v3 − Cartesia ink-whisper | +28.6 (+15.8 to +42.9) ✔ | +23.8 (+11.6 to +37.2) ✔ | +14.3 (+4.7 to +26.1) ✔ |
| ElevenLabs scribe_v3 − Turbo | +38.1 (+24.3 to +52.8) ✔ | +31.0 (+17.6 to +45.1) ✔ | +21.4 (+9.8 to +33.3) ✔ |
| Sarvam − RNNT | +11.9 (+0.0 to +23.1) | +11.9 (+0.0 to +23.1) | -2.4 (-7.9 to +0.0) |
| Sarvam − CTC | +28.6 (+12.8 to +43.9) ✔ | +26.2 (+10.8 to +41.9) ✔ | -2.4 (-7.9 to +0.0) |
| Sarvam − Medium | +21.4 (+9.7 to +34.1) ✔ | +21.4 (+9.7 to +34.1) ✔ | +7.1 (+0.0 to +15.8) |
| Sarvam − Cartesia ink-whisper | +26.2 (+11.4 to +41.5) ✔ | +21.4 (+7.7 to +35.7) ✔ | +11.9 (+0.0 to +24.4) |
| Sarvam − Turbo | +35.7 (+20.0 to +51.2) ✔ | +28.6 (+13.5 to +43.2) ✔ | +19.0 (+5.4 to +32.4) ✔ |
| RNNT − CTC | +16.7 (+4.5 to +30.2) ✔ | +14.3 (+0.0 to +28.9) | +0.0 (+0.0 to +0.0) |
| RNNT − Medium | +9.5 (-5.4 to +25.6) | +9.5 (-5.4 to +25.6) | +9.5 (+2.2 to +19.0) ✔ |
| RNNT − Cartesia ink-whisper | +14.3 (-2.7 to +33.3) | +9.5 (-6.8 to +27.3) | +14.3 (+4.7 to +26.1) ✔ |
| RNNT − Turbo | +23.8 (+6.8 to +41.3) ✔ | +16.7 (+0.0 to +34.9) | +21.4 (+9.8 to +33.3) ✔ |
| CTC − Medium | -7.1 (-27.9 to +14.3) | -4.8 (-25.5 to +15.9) | +9.5 (+2.2 to +19.0) ✔ |
| CTC − Cartesia ink-whisper | -2.4 (-21.7 to +17.9) | -4.8 (-23.8 to +14.7) | +14.3 (+4.7 to +26.1) ✔ |
| CTC − Turbo | +7.1 (-13.6 to +28.6) | +2.4 (-17.5 to +22.5) | +21.4 (+9.8 to +33.3) ✔ |
| Medium − Cartesia ink-whisper | +4.8 (-12.5 to +22.0) | +0.0 (-17.7 to +17.1) | +4.8 (-9.8 to +20.0) |
| Medium − Turbo | +14.3 (-2.6 to +31.0) | +7.1 (-10.0 to +23.7) | +11.9 (-2.8 to +26.8) |
| Cartesia ink-whisper − Turbo | +9.5 (-2.7 to +22.5) | +7.1 (-4.9 to +19.5) | +7.1 (-7.1 to +20.9) |

## Main score, phone

| System | STRICT | SOUND-ALIKE | HUMAN-JUDGED* |
|---|---|---|---|
| ElevenLabs scribe_v3 | 42/42 = 100.0 (91.6–100.0) | 42/42 = 100.0 (91.6–100.0) | 42/42 = 100.0 (91.6–100.0) |
| Sarvam | 41/42 = 97.6 (87.7–99.6) | 41/42 = 97.6 (87.7–99.6) | 41/42 = 97.6 (87.7–99.6) |
| RNNT | 38/42 = 90.5 (77.9–96.2) | 38/42 = 90.5 (77.9–96.2) | 42/42 = 100.0 (91.6–100.0) |
| CTC | 38/42 = 90.5 (77.9–96.2) | 38/42 = 90.5 (77.9–96.2) | 41/42 = 97.6 (87.7–99.6) |
| Medium | 32/42 = 76.2 (61.5–86.5) | 33/42 = 78.6 (64.1–88.3) | 39/42 = 92.9 (81.0–97.5) |
| Cartesia ink-whisper | 30/42 = 71.4 (56.4–82.8) | 31/42 = 73.8 (58.9–84.7) | 37/42 = 88.1 (75.0–94.8) |
| Turbo | 30/42 = 71.4 (56.4–82.8) | 32/42 = 76.2 (61.5–86.5) | 34/42 = 81.0 (66.7–90.0) |

## By type, phone (hits: strict / sound-alike / human*)

| System | Amounts | Phones | PINs | IDs |
|---|---|---|---|---|
| ElevenLabs scribe_v3 | 15 / 15 / 15 of 15 | 10 / 10 / 10 of 10 | 9 / 9 / 9 of 9 | 8 / 8 / 8 of 8 |
| Sarvam | 15 / 15 / 15 of 15 | 10 / 10 / 10 of 10 | 9 / 9 / 9 of 9 | 7 / 7 / 7 of 8 |
| RNNT | 14 / 14 / 15 of 15 | 8 / 8 / 10 of 10 | 8 / 8 / 9 of 9 | 8 / 8 / 8 of 8 |
| CTC | 14 / 14 / 14 of 15 | 8 / 8 / 10 of 10 | 8 / 8 / 9 of 9 | 8 / 8 / 8 of 8 |
| Medium | 10 / 11 / 15 of 15 | 8 / 8 / 10 of 10 | 8 / 8 / 8 of 9 | 6 / 6 / 6 of 8 |
| Cartesia ink-whisper | 7 / 8 / 14 of 15 | 8 / 8 / 8 of 10 | 8 / 8 / 8 of 9 | 7 / 7 / 7 of 8 |
| Turbo | 7 / 9 / 11 of 15 | 8 / 8 / 8 of 10 | 8 / 8 / 8 of 9 | 7 / 7 / 7 of 8 |

## By type with 95% CI, phone

| System | Mode | Amounts | Phones | PINs | IDs |
|---|---|---|---|---|---|
| ElevenLabs scribe_v3 | STRICT | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| ElevenLabs scribe_v3 | SOUND-ALIKE | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| ElevenLabs scribe_v3 | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| Sarvam | STRICT | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 7/8 = 87.5 (52.9–97.8) |
| Sarvam | SOUND-ALIKE | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 7/8 = 87.5 (52.9–97.8) |
| Sarvam | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 7/8 = 87.5 (52.9–97.8) |
| RNNT | STRICT | 14/15 = 93.3 (70.2–98.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 8/8 = 100.0 (67.6–100.0) |
| RNNT | SOUND-ALIKE | 14/15 = 93.3 (70.2–98.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 8/8 = 100.0 (67.6–100.0) |
| RNNT | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| CTC | STRICT | 14/15 = 93.3 (70.2–98.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 8/8 = 100.0 (67.6–100.0) |
| CTC | SOUND-ALIKE | 14/15 = 93.3 (70.2–98.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 8/8 = 100.0 (67.6–100.0) |
| CTC | HUMAN-JUDGED* | 14/15 = 93.3 (70.2–98.8) | 10/10 = 100.0 (72.2–100.0) | 9/9 = 100.0 (70.1–100.0) | 8/8 = 100.0 (67.6–100.0) |
| Medium | STRICT | 10/15 = 66.7 (41.7–84.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 6/8 = 75.0 (40.9–92.9) |
| Medium | SOUND-ALIKE | 11/15 = 73.3 (48.0–89.1) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 6/8 = 75.0 (40.9–92.9) |
| Medium | HUMAN-JUDGED* | 15/15 = 100.0 (79.6–100.0) | 10/10 = 100.0 (72.2–100.0) | 8/9 = 88.9 (56.5–98.0) | 6/8 = 75.0 (40.9–92.9) |
| Cartesia ink-whisper | STRICT | 7/15 = 46.7 (24.8–69.9) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |
| Cartesia ink-whisper | SOUND-ALIKE | 8/15 = 53.3 (30.1–75.2) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |
| Cartesia ink-whisper | HUMAN-JUDGED* | 14/15 = 93.3 (70.2–98.8) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |
| Turbo | STRICT | 7/15 = 46.7 (24.8–69.9) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |
| Turbo | SOUND-ALIKE | 9/15 = 60.0 (35.7–80.2) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |
| Turbo | HUMAN-JUDGED* | 11/15 = 73.3 (48.0–89.1) | 8/10 = 80.0 (49.0–94.3) | 8/9 = 88.9 (56.5–98.0) | 7/8 = 87.5 (52.9–97.8) |

## Dates and names, phone (never in the main score; not judged)

| System | Dates strict / sound-alike | Names strict / sound-alike |
|---|---|---|
| ElevenLabs scribe_v3 | 16/16 = 100.0 (80.6–100.0) / 16/16 = 100.0 (80.6–100.0) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| Sarvam | 15/16 = 93.8 (71.7–98.9) / 15/16 = 93.8 (71.7–98.9) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| RNNT | 14/16 = 87.5 (64.0–96.5) / 14/16 = 87.5 (64.0–96.5) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| CTC | 14/16 = 87.5 (64.0–96.5) / 14/16 = 87.5 (64.0–96.5) | 14/17 = 82.4 (59.0–93.8) / 14/17 = 82.4 (59.0–93.8) |
| Medium | 6/16 = 37.5 (18.5–61.4) / 6/16 = 37.5 (18.5–61.4) | 11/17 = 64.7 (41.3–82.7) / 11/17 = 64.7 (41.3–82.7) |
| Cartesia ink-whisper | 7/16 = 43.8 (23.1–66.8) / 7/16 = 43.8 (23.1–66.8) | 8/17 = 47.1 (26.2–69.0) / 8/17 = 47.1 (26.2–69.0) |
| Turbo | 7/16 = 43.8 (23.1–66.8) / 7/16 = 43.8 (23.1–66.8) | 7/17 = 41.2 (21.6–64.0) / 7/17 = 41.2 (21.6–64.0) |

## Paired differences between systems, phone, points (✔ = interval excludes zero)

| Pair | STRICT | SOUND-ALIKE | HUMAN-JUDGED* |
|---|---|---|---|
| ElevenLabs scribe_v3 − Sarvam | +2.4 (+0.0 to +7.9) | +2.4 (+0.0 to +7.9) | +2.4 (+0.0 to +7.9) |
| ElevenLabs scribe_v3 − RNNT | +9.5 (+2.2 to +18.8) ✔ | +9.5 (+2.2 to +18.8) ✔ | +0.0 (+0.0 to +0.0) |
| ElevenLabs scribe_v3 − CTC | +9.5 (+2.2 to +19.0) ✔ | +9.5 (+2.2 to +19.0) ✔ | +2.4 (+0.0 to +8.1) |
| ElevenLabs scribe_v3 − Medium | +23.8 (+11.6 to +37.2) ✔ | +21.4 (+9.5 to +34.1) ✔ | +7.1 (+0.0 to +15.7) |
| ElevenLabs scribe_v3 − Cartesia ink-whisper | +28.6 (+15.0 to +42.9) ✔ | +26.2 (+13.3 to +40.0) ✔ | +11.9 (+2.6 to +22.2) ✔ |
| ElevenLabs scribe_v3 − Turbo | +28.6 (+15.8 to +42.4) ✔ | +23.8 (+11.8 to +37.5) ✔ | +19.0 (+7.9 to +31.7) ✔ |
| Sarvam − RNNT | +7.1 (-2.6 to +17.1) | +7.1 (-2.6 to +17.1) | -2.4 (-7.9 to +0.0) |
| Sarvam − CTC | +7.1 (-2.5 to +17.8) | +7.1 (-2.5 to +17.8) | +0.0 (-6.8 to +7.0) |
| Sarvam − Medium | +21.4 (+7.3 to +35.7) ✔ | +19.0 (+5.6 to +32.6) ✔ | +4.8 (-4.5 to +14.6) |
| Sarvam − Cartesia ink-whisper | +26.2 (+11.1 to +41.3) ✔ | +23.8 (+9.5 to +38.9) ✔ | +9.5 (+0.0 to +20.9) |
| Sarvam − Turbo | +26.2 (+11.6 to +41.2) ✔ | +21.4 (+7.7 to +35.9) ✔ | +16.7 (+4.5 to +30.6) ✔ |
| RNNT − CTC | +0.0 (-6.5 to +7.0) | +0.0 (-6.5 to +7.0) | +2.4 (+0.0 to +8.1) |
| RNNT − Medium | +14.3 (+0.0 to +29.0) | +11.9 (-2.3 to +26.2) | +7.1 (+0.0 to +15.7) |
| RNNT − Cartesia ink-whisper | +19.0 (+2.4 to +36.4) ✔ | +16.7 (+0.0 to +33.3) | +11.9 (+2.6 to +22.2) ✔ |
| RNNT − Turbo | +19.0 (+2.1 to +36.6) ✔ | +14.3 (-2.2 to +31.6) | +19.0 (+7.9 to +31.7) ✔ |
| CTC − Medium | +14.3 (+0.0 to +28.9) | +11.9 (-2.1 to +25.6) | +4.8 (-4.4 to +14.6) |
| CTC − Cartesia ink-whisper | +19.0 (+2.6 to +35.6) ✔ | +16.7 (+0.0 to +32.6) | +9.5 (+0.0 to +20.6) |
| CTC − Turbo | +19.0 (+2.3 to +36.4) ✔ | +14.3 (-2.3 to +31.0) | +16.7 (+4.7 to +30.6) ✔ |
| Medium − Cartesia ink-whisper | +4.8 (-11.1 to +21.4) | +4.8 (-9.8 to +19.6) | +4.8 (-6.1 to +16.3) |
| Medium − Turbo | +4.8 (-11.1 to +21.1) | +2.4 (-12.5 to +18.2) | +11.9 (+0.0 to +26.2) |
| Cartesia ink-whisper − Turbo | +0.0 (-9.3 to +9.5) | -2.4 (-10.7 to +5.3) | +7.1 (-2.5 to +17.8) |

## Phone minus clean, paired, points

| System | STRICT | SOUND-ALIKE | HUMAN-JUDGED* |
|---|---|---|---|
| ElevenLabs scribe_v3 | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| Sarvam | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) | +0.0 (+0.0 to +0.0) |
| RNNT | +4.8 (-4.5 to +14.0) | +4.8 (-4.5 to +14.0) | +0.0 (+0.0 to +0.0) |
| CTC | +21.4 (+8.9 to +34.9) ✔ | +19.0 (+7.1 to +32.6) ✔ | -2.4 (-8.1 to +0.0) |
| Medium | +0.0 (-9.3 to +9.8) | +2.4 (-5.0 to +10.9) | +2.4 (-5.1 to +10.8) |
| Cartesia ink-whisper | +0.0 (-11.6 to +11.8) | -2.4 (-15.0 to +10.5) | +2.4 (-7.7 to +13.3) |
| Turbo | +9.5 (+2.3 to +19.0) ✔ | +7.1 (-2.5 to +17.6) | +2.4 (-5.4 to +10.0) |
