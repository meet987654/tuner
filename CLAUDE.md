# Tuner

Open-source tool for Indian voice-AI teams: benchmark speech-to-text (ASR) vendors on their own call
audio, fine-tune a small open model, and shadow-route before switching.

Read docs/PLAN.md before any task. It holds the scope, metrics, phases and "done when" checks.

## Rules

- Python 3.11+, Typer CLI, Pydantic models, pytest, ruff. Type hints everywhere.
- Work one phase at a time, in the order in docs/PLAN.md. Do not start the next phase unprompted.
- Every feature ships with tests. For bug fixes, write the failing test first.
- No live API calls in tests. Use recorded fixtures in tests/fixtures/.
- Never commit audio from private calls, real transcripts, API keys or .env files.
- Never invent benchmark numbers. Numbers in docs come only from committed outputs in runs/.
- Adapters are independent: one file per vendor or model, all implementing tuner/adapters/base.py.
- Small, reviewable commits with clear messages.
- Never add Co-Authored-By lines or any AI attribution to commits, PRs or docs.
- After each task, end with: files changed, how to run it, and anything left unverified.

## Commands

- Install: `pip install -e ".[dev]"`
- Test: `pytest -q`
- Lint: `ruff check . && ruff format --check .`
- CLI: `tuner --help`

## Glossary

- **ASR**: automatic speech recognition (speech-to-text).
- **Utterance**: one short audio segment (2-20 s) with one reference transcript.
- **Gold set**: human-corrected reference transcripts with tags.
- **WER / CER**: word / character error rate. Lower is better.
- **Normalized WER**: WER after the Indian normalizer (numbers, lakh/crore, script variants).
- **Entity accuracy**: exact-match rate on amounts, phone numbers, PIN codes, dates and names.
- **Shadow-route**: send live audio to a candidate model in parallel; the caller only gets the
  primary result.
