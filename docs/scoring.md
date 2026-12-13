# How Tuner scores

Every system's output is compared with the reference text of each utterance.

## Raw and normalized

Tuner reports both:

- **Raw WER / CER**: the text as written. Only extra whitespace is ignored; case,
  punctuation, script and number format all count as errors.
- **Normalized WER / CER**: both the reference and the output first go through the
  Indian normalizer (`tuner/normalize`), so "₹2,50,000", "2.5 lakh", "dhai lakh" and
  "ढाई लाख" are the same answer.

The normalizer:

1. folds Unicode (nukta, chandrabindu, zero-width joiners, Devanagari digits) and lowercases;
2. rewrites dates `12/03/2024` as `12 march 2024` (day first, as in India), removes
   Indian digit grouping (`2,50,000` to `250000`) and ordinal suffixes (`12th` to `12`);
3. removes punctuation and symbols, keeping decimal points;
4. unifies spelling variants from `tuner/normalize/lexicon.tsv`: English loanwords become
   Roman ("लोन" to "loan"), Roman-script Hindi becomes Devanagari ("nahi" to "नहीं");
5. drops currency words (रुपये, rupees, Rs) and fillers (umm, हम्म);
6. turns number words into digits, in Hindi, Roman-script Hindi and English, with
   lakh/crore and the Hindi fractions ढाई, डेढ़, साढ़े, सवा, पौने ("साढ़े तीन लाख" to `350000`);
7. joins digits spoken one by one, phone numbers (10 digits, no +91 or 0 prefix) and PIN
   codes written in two halves.

The golden tests in `tests/test_normalize.py` show every rule with examples.

**Known limits:** English years said as pairs ("twenty twenty four") stay as `20 24`;
"saath" (60) and "अरब" (10^9) are not converted because they are also common words;
Roman-script Hindi number words cover common forms only.

## Metrics

| Metric | Definition |
| --- | --- |
| WER | (substitutions + deletions + insertions) / reference words, summed over all utterances, computed with jiwer |
| CER | The same over Unicode code points (a Devanagari vowel sign is one character; spaces count) |
| Entity accuracy | Share of tagged entities whose normalized form (from `value`, else `text`) appears as whole words in the normalized output |
| Confidence interval | 95% paired bootstrap over utterances: 5,000 resamples, seed 0, the same resamples for every system |

The paired bootstrap also gives, for every pair of systems, a CI on the difference in
WER and the share of resamples in which one beats the other. When that CI excludes zero,
the gap is unlikely to be luck of the sample.
