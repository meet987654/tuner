# Demo data

Tuner's public demo uses 300 Hindi utterances from **Kathbath**, a dataset of people
reading Hindi sentences aloud, released by AI4Bharat (IIT Madras). No audio or transcripts
are stored in this repository; `scripts/fetch_demo_data.py` downloads them into `data/`,
which is gitignored.

## Source

| | |
| --- | --- |
| Dataset | Kathbath, part of IndicSUPERB ([paper](https://arxiv.org/abs/2208.11761)) |
| Where | https://huggingface.co/datasets/ai4bharat/Kathbath (gated: log in and accept the conditions) |
| Revision | `5b9e92849222026d9141acba4e8434fe816396bf` |
| Part used | Row groups 0, 5, 10, 15 of both `hindi/valid-0000{0,1}-of-00002.parquet` (about 140 MB downloaded), clips taken round-robin across the 8 groups |
| Fetched | 2026-12-13 |
| References | **Kathbath reference transcripts, not hand-corrected.** They come with the dataset; nobody on this project has checked them. |

## Licence

AI4Bharat's licence statement ([IndicSUPERB README](https://github.com/AI4Bharat/IndicSUPERB#license),
repeated on the Hugging Face card):

> The IndicSUPERB dataset is released under this licensing scheme:
> - We do not own any of the raw text used in creating this dataset. The text data comes
>   from the IndicCorp dataset which is a crawl of publicly available websites.
> - The audio transcriptions of the raw text and labelled annotations of the datasets have
>   been created by us.
> - We license the actual packaging of all this data under the Creative Commons CC0
>   license ("no rights reserved").
> - To the extent possible under law, AI4Bharat has waived all copyright and related or
>   neighboring rights to the IndicSUPERB dataset.
> - This work is published from: India.

The Hugging Face metadata field says `cc-by-4.0` instead. Both allow use in a public demo.
We follow the stricter one: credit AI4Bharat and cite the paper above.

## Reproduce

```bash
pip install -e ".[demo]"
export HF_TOKEN=...   # read token; your account must have accepted the conditions
python scripts/fetch_demo_data.py --out data/raw/kathbath_hindi --count 300
tuner ingest data/raw/kathbath_hindi --out data/demo --no-segment
tuner gold init data/demo --sample 300 --stratify lang,quality
```

## What's in it

From `data/demo/gold/gold.jsonl` after the commands above. The file uses the gold-set
format, but every line is `draft`: the text is the Kathbath reference transcript, not a
hand-corrected one.

| | |
| --- | --- |
| Utterances | 300 (27.5 min) |
| Duration | 2.3-12.8 s each, median 5.2 s |
| Audio | 16 kHz mono wav (as distributed), no `--telephony` |
| `language_mix` | `hi`: 300 |
| `audio_quality` | `good`: 257, `fair`: 43, `poor`: 0 (guessed from SNR, median 36 dB) |
| `labels` | none (no clip under 2 s, no telephony) |
| Speakers | 20 (from file names): 189 clips female, 111 male; 2-35 clips per speaker |
| Transcripts | all Devanagari; no digits or Roman letters |

## Limits of this demo

- **Not call audio.** It's clean, read speech at 16 kHz. Real calls are 8 kHz,
  spontaneous, noisy and code-mixed. Use `--telephony` to approximate the phone band.
- **Small speaker mix.** The files are grouped by speaker, so 8 row groups reach 20
  speakers. Scores won't generalise far beyond these voices.
- **Few entities.** Kathbath transcripts spell numbers out as words and contain no
  Hinglish, so entity accuracy and code-mixing are barely tested.
- **References not hand-corrected.** Kathbath's transcripts are used as-is; errors in
  them count against every system equally.
- **Tags are machine guesses.** All 300 lines are `draft`; nobody has corrected them yet.
