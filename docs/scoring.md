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

## Hinglish and numbers sets

A run with `gold_profile: hinglish-numbers` scores entities only. It reports no WER or CER:
the references are Roman and most outputs are Devanagari, so an error rate would mostly
measure the script.

| Reported | Entity types |
| --- | --- |
| Main score | amounts, phones, PINs and IDs, pooled and one by one, each with its count |
| Apart, never in the main score | dates, names |

Intervals on a single system are 95% Wilson intervals on the count. Gaps between systems
use the paired bootstrap above, on the STRICT main score.

Every score is given twice. **STRICT** accepts correct spellings only. **SOUND-ALIKE** also
accepts the misspellings listed below.

### What counts as the same

- **Numbers**: digits, Hindi number words in Devanagari or Roman (1-99, sau, hazaar, lakh,
  crore), English number words in Roman or Devanagari (टू थाउज़ेंड). saadhe, sava and paune
  mean plus a half, plus a quarter and minus a quarter, so "sava baarah sau" is 1225 and
  "saadhe baarah sau" is 1250.
- **Prices said in two halves**, in English words in either script, for amounts only: "four
  ninety nine" is 499, "nineteen sixty five" is 1965, "twenty three forty" is 2340. The words
  must be exactly those two halves, the second from 10 to 99. Phones, PINs and IDs are never
  read this way.
- **A different number never passes**: an amount does not count with another number run into
  it, a phone number or PIN must be the whole run of digits (a phone may start +91 or 0), and
  a bare "hazaar" or "lakh" after an unreadable word is not taken as one thousand or one lakh.
- **IDs**: spaces, hyphens and case are ignored, and letters may be spelled out in Devanagari
  (ओडी is OD, सीएमपी is CMP).
- **Dates**: parso, kal, agle, weekdays, month names and time-of-day words match across
  scripts.
- **Names**: the same Roman spelling, or a Devanagari spelling that reads as it (रोहन मेहता
  is Rohan Mehta). Plain tables, no transliteration library.

### Known limits

- Anglicised names spelled unlike they sound do not match (दिल्ली is not Delhi, अय्यर is not
  Iyer). This is one reason names stay out of the main score.
- A number missing its last words can still be read as a smaller number; it then only passes
  if that smaller number is the tagged one.
- A misspelled digit on its own, such as पाच or पैतालीस, fails even in SOUND-ALIKE: a
  misspelled unit counts only beside सौ, हजार, lakh and so on, so it is missed in phone
  numbers, PINs and dates read out digit by digit or in pairs.
- English number words misspelled in Devanagari, such as सिकस or एऐट, are never accepted.
- The spoken forms तिरालीस and तेरालीस of 43 are not recognised.
- Words run together, such as पैतीसौ for पैंतीस सौ or दोहजार for दो हजार, are not split.
- Date and time words have no SOUND-ALIKE spellings, so परसो and अगस्ट fail.

The five limits above were found in the first benchmark on this set, after the rules were
frozen. They lower scores, mostly for systems that write numbers as words.

### Accepted misspellings (SOUND-ALIKE only)

Made by these rules from every correct spelling except English number words written in
Devanagari, and never from any system's output:
औ written as ओ; ऐ written as ए; anusvara left out; final ह written as ा; र conjunct written in full; doubled consonant written once; long vowel written short; au written as o; final ah written as a; aa written as a. A form that is a correct spelling of a number, or that two
different numbers would share, is left out. Each counts only in a number: a unit next to
सौ, हजार, lakh and so on, or such a word after a number. So "सो" after "teis" is सौ, and on
its own it is not.

| Stands for | Accepted |
| --- | --- |
| billion | bilion |
| million | milion |
| sau | so |
| अट्ठाईस | athaais, अठाइस |
| अट्ठानबे | athaanve, athanve, अठानबे, अठानवे |
| अट्ठावन | athaavan, athavan, अठावन |
| अट्ठासी | athaasi, athasi, अट्ठासि, अठासि, अठासी |
| अठहत्तर | athhatar, अठहतर |
| अठारह | athaara, athara, atthaara, atthara, attharah, अट्ठारा, अठारा |
| अडतालीस | अडतालिस |
| अडतीस | अडतिस |
| अस्सी | asi, अस्सि |
| आठ | ath |
| इकतालीस | इकतालिस |
| इकतीस | ikatis, इकतिस, इकत्तिस |
| इकहत्तर | ikhatar, इकहतर |
| इक्कीस | ikees, ikis, इकिस, इकीस, इक्किस |
| इक्यासी | इक्यासि |
| उनतालीस | उनतालिस, उन्तालिस |
| उनतीस | उनतिस, उन्तिस |
| उनहत्तर | unhatar, उनहतर |
| उन्नीस | unis, उनिस, उनीस, उन्निस |
| उन्यासी | उनयासि, उनासि, उन्यासि |
| ग्यारह | gyaara, gyara, ग्यारा |
| चवालीस | chauvalis, chovaalis, chovalis, चवालिस, चोवालिस, चोवालीस, चौवालिस |
| चालीस | चालिस |
| चौंतीस | chontees, chontis, चोंतिस, चोंतीस, चोतिस, चोतीस, चौंतिस, चौतिस |
| चौंसठ | chonsath, चोंसठ, चोसठ, चौसठ |
| चौदह | chauda, choda, chodah, चोदह, चोदा, चौदा |
| चौबीस | chobees, chobis, चोबिस, चोबीस, चौबिस |
| चौरानबे | choraanve, choranve, चोरानबे, चोरानवे |
| चौरासी | choraasi, chorasi, चोरासि, चोरासी, चौरासि |
| चौवन | chovan, चोंवन, चोवन |
| चौहत्तर | chauhatar, chohatar, chohattar, चोहतर, चोहत्तर, चौहतर |
| छत्तीस | chhatees, chhatis, छतिस, छतीस, छत्तिस |
| छप्पन | chhapan |
| छब्बीस | chhabees, chhabis, छब्बिस |
| छह | cha, chha |
| छियानबे | chhiyanve |
| छियालीस | chhiyalis, छियालिस |
| छियासठ | chhiyasath |
| छियासी | chhiyasi, छियासि |
| छिहत्तर | chhihatar, छिहतर |
| तिरासी | तिरासि |
| तिहत्तर | tihatar, तिहतर |
| तीन | तिन |
| तीस | तिस |
| तेरह | tera, तेरा |
| तैंतालीस | तेंतालिस, तेतालिस, तेतालीस, तैंतालिस, तैतालिस, तैतालीस |
| तैंतीस | तेंतिस, तेतिस, तेतीस, तैंतिस, तैतिस, तैतीस |
| नब्बे | nabay, nabe |
| नवासी | नवासि, नव्वासि |
| नौ | no, नो |
| पंद्रह | pandra, पंदरह, पंदरा, पंद्रा, पदरह, पदरा, पद्रह, पद्रा, पन्दरह, पन्दरा, पन्द्रा |
| पचहत्तर | pachatar, pachhatar, पचहतर |
| पचासी | पचासि |
| पच्चीस | पचिस, पचीस, पच्चिस |
| पांच | पाच |
| पैंतालीस | पेंतालिस, पेंतालीस, पेतालिस, पेतालीस, पैंतालिस, पैतालिस, पैतालीस |
| पैंतीस | पेंतिस, पेंतीस, पेतिस, पेतीस, पैंतिस, पैतिस, पैतीस |
| पैंसठ | पेंसठ, पेसठ, पैसठ |
| बत्तीस | batees, batis, बतिस, बतीस, बत्तिस |
| बयालीस | बयालिस, बियालिस |
| बयासी | बयासि |
| बहत्तर | bahatar, बहतर |
| बानबे | banbe |
| बारह | baara, bara, बारा |
| बीस | बिस |
| शून्य | शुन्य, सुन |
| सतहत्तर | satatar, sathatar, सतहतर |
| सत्तर | satar, सतर |
| सत्ताईस | sataais, satais, सताइस, सताईस |
| सत्तानबे | sataanve, satanve, सतानबे, सतानवे |
| सत्तावन | sataavan, satavan, सतावन |
| सत्तासी | sataasi, satasi, सतासि, सतासी, सत्तासि |
| सत्रह | satra, सतरह, सतरा, सत्रा |
| साठ | sath |
| सात | sat |
| सैंतालीस | सेंतालिस, सेंतालीस, सेतालिस, सेतालीस, सैंतालिस, सैतालिस, सैतालीस |
| सैंतीस | सेंतिस, सेंतीस, सेतिस, सेतीस, सैंतिस, सैतिस, सैतीस |
| सोलह | sola, सोला |
| सौ | सो |
