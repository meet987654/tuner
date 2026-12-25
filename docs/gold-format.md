# Gold-set format

The gold set is the answer key. It holds short clips of your call audio, each with the words
a person actually heard, checked by a human. Tuner scores every speech-to-text system
against it, so the scores can only be as good as these transcripts.

## Where it lives

```text
data/
  manifest.jsonl      # every utterance `tuner ingest` cut, one per line
  audio/              # the utterances as 16 kHz mono wav files
  gold/
    gold.jsonl        # the gold set: one utterance per line
```

Each file is [JSON Lines](https://jsonlines.org/): one JSON object per line, UTF-8, so
Devanagari is stored as-is. Both files are plain text, easy to diff and fine to edit by hand.

## One line of gold.jsonl

```json
{
  "id": "call1_0003",
  "audio_path": "../audio/call1_0003.wav",
  "reference_text": "मुझे 2.5 lakh का loan चाहिए, pin code 400001",
  "tags": {
    "language_mix": "hi-en",
    "audio_quality": "fair",
    "entities": [
      {"type": "amount", "text": "2.5 lakh", "value": "250000"},
      {"type": "pin", "text": "400001", "value": null}
    ],
    "labels": []
  },
  "status": "corrected"
}
```

(Shown over several lines here; in the file it sits on a single line.)

| Field | What it means |
| --- | --- |
| `id` | Unique name of the utterance. It comes from the recording's path plus a number: `sub/call1.wav` gives `sub__call1_0001`, `sub__call1_0002`, and so on. |
| `audio_path` | The clip, relative to the folder that holds `gold.jsonl`. |
| `reference_text` | Exactly what was said. Empty until someone writes or checks it. |
| `tags.language_mix` | `hi` (Hindi), `en` (English), `hi-en` (code-mixed Hinglish), `other`, or `unknown`. Tag the language spoken, not the script it's written in. |
| `tags.audio_quality` | `good`, `fair`, `poor`, or `unknown`. |
| `tags.entities` | The words that matter most to a call flow (see below). |
| `tags.labels` | Flags copied from ingest: `short` (under 2 s) and `telephony` (passed through 8 kHz with `--telephony`). |
| `tags.speaker` | Optional. Who is talking. Left out when unknown. |
| `status` | `draft` (machine-made, not yet checked) or `corrected` (a human checked the text and tags). |
| `original_text` | Optional. The `reference_text` from before the first save in `tuner gold serve`. Later saves don't change it. |
| `corrected_at` | Optional. UTC time of the last save in `tuner gold serve`, such as `2026-12-22T09:30:00Z`. |

## Entities

An entity is a piece of the transcript that breaks a call if it's misheard. Entity accuracy
is Tuner's headline metric, so tag every one you hear.

| `type` | Examples |
| --- | --- |
| `amount` | "2.5 lakh", "₹2,50,000", "dhai sau rupaye" |
| `phone` | "98765 43210" |
| `pin` | "400001" |
| `date` | "12 March", "kal", "15/08/2024" |
| `name` | "Ravi Kumar" |
| `id` | Order, policy, loan or ticket numbers |

- `text` must be copied **exactly** as it appears in `reference_text`. Tuner rejects the file
  if it doesn't match.
- `value` is optional: the canonical form, such as `"250000"` for "2.5 lakh". It lets "2.5
  lakh" and "250000" count as the same answer.

## Writing the reference text

- Write what was said, not what was meant. If the caller said "dhai lakh", write "dhai lakh",
  not "2.5 lakh".
- Keep each word in the script the speaker would naturally use: Hindi words in Devanagari,
  English words like "loan" or "EMI" in Roman. Be consistent across the set.
- Write numbers the way they were spoken: digits for digit strings ("400001"), words for
  spoken amounts ("dhai lakh").
- Leave out fillers ("umm", "haan haan") only if you do so everywhere.
- If a part can't be made out, keep the clip and write `[inaudible]` for that part. If none
  of it can be made out, delete the line.

## How a gold set is made

1. `tuner ingest ./calls --out data/ --redact` cuts recordings into clips of 0.8-20 s
   (`--min-sec`, `--max-sec`), starting a new clip at pauses of 0.8 s or more
   (`--split-pause`), and writes `data/manifest.jsonl`. Transcripts can't be lined up with
   the pieces, so they are dropped. For a dataset that is already clipped, use
   `--no-segment`: each file stays one clip and its same-name `.txt` transcript is kept
   (redacted with `--redact`). `--telephony` passes audio through 8 kHz to make it sound
   like a phone line.
2. `tuner gold init data/ --sample 300 --stratify lang,quality` picks 300 clips, keeping the
   same mix of language and audio quality as the whole set, and writes them as `draft` lines
   to `data/gold/gold.jsonl`. The same `--seed` always picks the same clips.
3. A person listens to each clip, fixes `reference_text`, the tags and the entities, and sets
   `status` to `corrected`. The correction page (below) does all of this.

`gold init` refuses to overwrite an existing `gold.jsonl`, because that file holds human
work. Use `--force` only when you mean to start over.

## Recording your own set

`tuner gold import-recordings` builds a draft set from your own readings of a numbered
script:

```bash
tuner gold import-recordings ../my-recordings --script ../my-recordings/script.md --speaker s1
```

Each script line is a numbered sentence with its entities in brackets, such as
`4. Paanch lakh ka order hai. [amount: 500000]`. File `4.m4a` or `04.wav` is its
recording (`.m4a` needs PyAV, which comes with `pip install "tuner-asr[whisper]"`). Clips go
to `data/hinglish/gold/` (`--out`) as 16 kHz mono wav, tagged `hi-en`, with status `draft`.
The command prints each recording's length, level, clipping, noise and edges, and lists
every bracket value it can't find exactly once in its sentence.

Run it again after recording more: clips already in the set, and their audio, are left as
they are. To re-import one, delete its line. The recordings are only read; keep them and the
script outside the repository.

## The correction page

`tuner gold serve data/gold` opens the set at <http://127.0.0.1:8765/> (`--port` changes
it). Only this computer can reach it, and audio is read from where it already is.

- **Save** writes the text, tags and both dropdowns to `gold.jsonl`, sets `status` to `corrected`, stamps
  `corrected_at`, and keeps the first version in `original_text`. Save a clip even when its
  text was already right: that is how it gets marked as checked.
- **Skip** drops unsaved edits and goes to the next uncorrected clip. Nothing is written.
- **Next** goes to the next clip in the file, corrected or not.
- Keys: Ctrl+Enter saves and goes to the next uncorrected clip, Ctrl+S saves, Alt+K skips,
  Alt+N is Next, Alt+P plays or pauses.
- If an edit removes the words of a tagged entity, the page asks before it drops that tag.
- The **Language** and **Audio quality** dropdowns set `tags.language_mix` and
  `tags.audio_quality`. They offer only the values in the table above and start at what the
  file holds. Like text edits, a change is written when you save.
- Text is stored as typed, in Devanagari, Roman or both. Only line breaks and spaces at the
  ends are cleaned up; the normalizer runs at scoring time, not here.
- Each save replaces the file in one step, so a crash can't leave it half written. If the
  clip was changed elsewhere since the page loaded it, the save is refused.

### Tagging entities

1. Select the words in the reference text, by dragging or double-clicking. A partial
   selection grows to whole words and leaves off punctuation around them.
2. Press the button for the type (`+ amount`, `+ name`, ...), or Alt+1 to Alt+6 in the same
   order. The words are highlighted and the tag joins the list.
3. For `amount`, `phone` and `pin`, check the value. Plain digits are filled in for you
   ("₹2,50,000" gives `250000`); for spoken forms such as "dhai lakh", type it yourself.
4. In the list, change the type, press **Use selection** to point the tag at other words, or
   press **Remove**. Nothing is written until you save the clip.

On save, every tag must match whole words in the text: "40000" doesn't match "400001". The
file stores a tag's words but not their position, so if the words are said twice, both
places are highlighted. Tag them twice only if you want both to count.

To see one system's output next to the reference, add `--run runs/my-run --system NAME`.
Run folders hold text only for each system's worst examples; the rest comes from the local
cache (`--cache`). Clips found in neither show no output. Trust your ears first: copying a
system's output into the reference makes that system look better than it is.

## Tags that `gold init` guesses

Both guesses are rough starting points for the human to fix:

- **language_mix** is guessed from the script alone. Devanagari only is `hi`; Devanagari and
  Roman together is `hi-en`. Roman script only, or no text, is `unknown`, because romanised
  Hindi and English look the same to a script check.
- **audio_quality** is guessed from a rough signal-to-noise estimate: 25 dB or more is
  `good`, 12-25 dB is `fair`, below that is `poor`. Recordings at 8 kHz (phone audio), real or
  simulated with `--telephony`, are never guessed better than `fair`.

## Privacy

Gold sets built from your own calls contain personal data. Keep them out of this
repository: `.gitignore` already excludes `data/` and audio files. `--redact` masks phone
numbers, account and card numbers and emails in transcripts. It does not catch names or
numbers that are spelled out in words, so check by hand before sharing anything.
