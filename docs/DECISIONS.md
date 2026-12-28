# Design decisions

The theory brief (5-Gate Dravidian Root-First Theory, v1.2) leaves several rules open or in conflict. This file records how v0.1 resolves each one, so the choice can be revisited instead of rediscovered.

## D-01 Neutral mode for TB-01 (default on)

**Brief:** TB-01 says a word that passes G1 and G2 must never be classified as an Indo-Aryan loan.

**Problem:** assigning a Dravidian root is itself the etymological claim. Applied literally, TB-01 settles the outcome before Gate 5 is read.

**Decision:** if a word passes G1 and G2 but Gate 5 finds a Tamil form explained by an Indo-Aryan word with a clear PIE root (`IA_LOAN_DEPENDENT`), the word is tagged `CONTESTED_ORIGIN` and sent to Queue A. A reviewer decides. Collisions and reverse borrowing are unaffected and still resolve towards native, as the brief says.

The weak-root check is symmetric to Gate 5. A root attested in only one sister language gives tA = 0.5 and s2 = 0.675, below the G2 pass mark. When such a word also has an Indo-Aryan counterpart, it is tagged `CONTESTED_ORIGIN` (Queue A) instead of native.

`EngineConfig(neutral_mode=False)` (`verchol --literal`) restores the brief's literal TB-01.

## D-02 Gates decide the tag; the score is confidence

**Brief:** score bands (4.50–5.00 pure native, 3.50–4.50 convergent…) and gate preconditions both decide the tag.

**Problem:** they disagree on the brief's own benchmarks. நீர் scores 4.89 and பூசைகள் 4.65, both inside the 4.50–5.00 band that requires `NO_COLLISION`, yet both are `SUBSTRATE_REVERSE_BORROWING` and expected in Queue A. பொக்கணி scores 4.70 and is also expected in Queue A.

**Decision:** gate results decide the tag and queue. The 0–5 score is shown as confidence. Score bands are used only where the gates leave the outcome open, such as the 4.50 threshold for `PURE_NATIVE_DRAVIDIAN` when there is no collision.

## D-03 Gate pass thresholds

The brief uses "G1 PASS" and "G2 PASS" without numbers. v0.1 uses:

- G1 pass: s1 ≥ 0.5 (at least one native derivative)
- G2 pass: s2 ≥ 0.75, which in practice needs tA = 1 and tB = 1

## D-04 Discrete gate values; reviewer overrides are logged

Rules emit only the brief's discrete steps. A reviewer may override s1, tA, tB, s3, s4 or the G5 class, but only to one of the same discrete values, with a mandatory reason and an optional source. Every override is kept in an append-only table and the word is re-scored immediately, so any score can be reproduced.

## D-05 Tier B for a bare word

A word with no suffix (நீர்) has nothing for Tier B to test. If Tier B always passed, a bare loanword would get a free 0.35 on s2. v0.1 makes Tier B follow Tier A for bare words: it passes only if the root is Dravidian.

## D-06 Gate 1 and Tier A from counts

- s1: 1.0 for ≥ 2 native derivatives, 0.5 for one, 0.0 for none (as the brief).
- tA: 1.0 for cognates in ≥ 2 sister languages, 0.5 for exactly one, 0.0 for none. Branch spread is recorded but not yet scored. கடல், attested only in South Dravidian, must reach 5.00 in the brief.

## D-07 Gate 5 classification from evidence

The brief defines the G5 classes by outcome, not by input. v0.1 derives the class from two facts about each Indo-Aryan form: its relation to the Tamil word (`overlap` or `source`) and whether it has a clear PIE root (`yes`, `no`, `unknown`).

| Relation | PIE root | Native evidence (s1 or tA > 0) | G5 class |
| --- | --- | --- | --- |
| any | no | yes | `SUBSTRATE_REVERSE_BORROWING` |
| any | no | no | `UNCLASSIFIED_SUBSTRATE_OR_LOAN` |
| overlap | yes / unknown | any | `COLLISION_DETECTED` |
| source | yes | any | `IA_LOAN_DEPENDENT` |
| source | unknown | any | `SUBSTRATE_AMBIGUOUS` |

With several IA forms, the worst class wins. A reviewer can override the class.

## D-08 EC-G5-01/02 gap

The brief covers reverse borrowing with s2 ≥ 0.75 and s2 < 0.40, but not 0.40–0.75. v0.1 tags the whole range below 0.75 `SUBSTRATE_AMBIGUOUS` and sends it to Queue A.

## D-09 Queue B vs Queue C

Both share the 2.50–3.50 band in the brief. v0.1 sends a word to Queue C when the root gates pass but the sense is not concrete, and to Queue B otherwise.

## D-10 Benchmark evidence is the brief's, not verified scholarship

`data/seed/benchmarks.jsonl` encodes the brief's claims (roots, derivatives, cognates, PIE status) so the six benchmarks are reproducible. Every record is cited as `theory-brief-v1.2` and still has to be checked against DEDR and the Madras Tamil Lexicon. Cognate forms are left blank where the brief gives none.

## D-11 Numbering of the substrate edge cases

The brief names EC-G5-01 to EC-G5-05 but lists four bullets. v0.1 numbers them: 01 reverse borrowing with s2 ≥ 0.75, 02 reverse borrowing with low s2, 03 contracted compounds, 04 divergent senses, 05 re-borrowed loops.

## D-12 Tier A cognates looked up in DEDR

With `--dedr <dir>` (or `VERCHOL_DEDR` for the API), a root is matched against the Tamil forms of the extracted DEDR entries, by exact transliteration. Without the flag nothing changes.

- Exactly one entry: its non-Tamil forms replace the cognates supplied with the word, cited by entry number.
- No entry, or several homonymous entries: the supplied cognates are kept and the evaluation is flagged `DEDR_NOT_FOUND` or `DEDR_AMBIGUOUS:<entries>`. The engine never picks a homonym. A hypothesis can pin one with `dedr_entry`. Pinned by the owner in the benchmarks: நீர் to 3690 (water) and பூ to 4345 (flower).

- A match only in the appendix is flagged `DEDR_NON_DRAVIDIAN:<entry>` and supplies no cognates (D-13).

Stored evidence stays as supplied; the lookup is applied each time it is read.

## D-13 What counts as a cognate in the DEDR extraction

`scripts/extract_dedr.py` follows DEDR's own front matter (sections 9, 46-48, 51):

- Forms after ` / ` are notes on Indo-Aryan. They are not cognates; the note is kept as printed in `indo_aryan_note`.
- `gloss` is the English printed after a form, needed to tell homonyms apart (D-16).
- Items marked `?` are kept as `"doubtful": true` but never count for Tier A.
- Appendix groups 1-61 are, in DEDR's words, "of Indo-Aryan or other non-Dravidian origin". They are extracted as `App. n` and never supply cognates.
- Cross-references ("Cf. 984 Ta. oy") belong to another group and are left out.
- DEDR's `r̤` and ISO 15919 `ḻ` (ழ) are treated as the same letter when matching.
- `�` marks a glyph the online edition has not encoded.
- Entries printed in sections (a), (b)... are one entry. English glosses that the online edition printed in bold are dropped, and the script lists them.

Entries 1119, 3993, 4055 and 4453 are absent from the online pages; see D-36. Five numbers misprinted online (such as 1287 for 2187) are corrected by their place in the sequence.

Two choices are Verchol's, not DEDR's:

- **Branches.** DEDR lists languages south to north without naming branches. The extraction uses the usual four-way grouping, with Telugu, Gondi, Konḍa, Pengo, Manḍa, Kui and Kuwi as South-Central. Branch is recorded but not scored (D-06). Open for review.
- **What is a separate language.** Every DEDR siglum counts as one, including close relatives of Tamil such as Iruḷa and the Kuṟumba varieties. So Malayalam + Iruḷa gives tA = 1.0. Confirmed by the owner, 2026-12-23.

## D-14 Madras Tamil Lexicon as a second opinion (report only)

With `--mtl <dir>` (or `VERCHOL_MTL` for the API), each evaluation also states what the Lexicon prints. **No gate, score, tag or queue changes.** It is a note for reviewers. Decided by the owner, 2026-12-23.

- `MTL:<headword>: …` (Gate 5) gives the origin of every entry spelled like the word, with the Lexicon's own certainty (certain, probable, doubtful, compare). Homonyms are all listed; none is picked. `[marked non-Tamil]` is the editors' asterisk, which they used only up to page 506.
- `MTL_SHARING_ROOT:<root> <count>` (Gate 1) counts the words the Lexicon derives from the root with certainty or probability, compounds included. Homonymous roots are counted apart.
- `MTL_NOT_FOUND`: the word has no entry.

Two reasons the Gate 1 count is not scored: a loan also has Tamil compounds built on it (காலம் does), so the count alone does not show a native root; and the Lexicon lists many words under a stem spelled differently from the brief's root.

The origin is the immediate source, not the ultimate one (Lexicon, plan of the work, IV). `scripts/extract_mtl.py` lists the reading rules.

## D-15 Open: the root of பொக்கணி and பொக்குவாய்

The benchmarks give the root பொள் for both. The owner says (2026-12-23) that this root came from an AI, may be wrong, and that பொக்கு may or may not come from பொள். The benchmarks keep it as an unverified claim (D-10) until a source settles it.

- **Against:** DEDR puts *pokku*, *pontu* and *pottal* in 4452, apart from *poḷ* and *poḷḷu* in 4560. The Lexicon derives பொக்கு² "hollow in a tree" from பொ-, பொந்து and பொத்தல் from பொத்து, and பொள்¹ "hole" from பொள்ளு-.
- **For:** only the meanings. In the Lexicon பொள்ளு- is "to bore, make a hole" and "to blister", and பொள்ளல் is also "hollow in a tree"; பொக்கு is "hollow in a tree" and "to be blistered". Neither dictionary links the two families.
- **பொக்கணி itself:** the Lexicon gives no origin, and "rice mortar", "large, open navel" and "a kind of drinking vessel", not "pond". DEDR has *pokkaṇi* only in 4460, with *pokkuḷ* "navel".

Taking 4452 as the root entry instead leaves the tag, queue and score of both benchmarks unchanged.

## D-16 Agreed direction for the pipeline (owner, 2026-12-23; built in D-17)

The five gates and the benchmarks stay as they are.

- **DEDR decides first, then the Madras Tamil Lexicon.** The Lexicon is used where DEDR has nothing. Reason: the Lexicon labels words foreign that DEDR lists as Dravidian. Found in the data: மீன் "fish" from Sanskrit *mīna* (DEDR 4885), அனல் (327), தூள் (3283), ஈழம் (549, 550).
- **Every decision names its source** (dictionary, entry, link), and more dictionaries can be added later.
- **Hybrid is its own label.** A word is split into its parts, each part is looked up, and a word with both a Tamil and a foreign part (எலிப்பாஷாணம்) is a hybrid, neither Tamil nor foreign.
- A Grantha letter marks a part as foreign, not as Sanskrit in particular.

This replaces "report only" in D-14 once it is built. A spelling shared by different words is matched by meaning, never by spelling alone: பூசை is in DEDR only as "cat" (4355), which says nothing about பூசை "worship". Where the meaning does not settle it, the word goes to the owner for review.

## D-17 How the pipeline decides (built 2026-12-23)

`engine/verchol/origin.py`, from the plan the owner approved (`docs/PLAN.md`). It runs beside the gates and changes none of their results. The gates remain as extra notes on unclear words.

Labels: `tamil`, `other_dravidian`, `foreign`, `hybrid`, `foreign_or_hybrid` (only the asterisk says so) and `unclear`. Every Lexicon entry behind a spelling is decided apart; a word gets one label only if they agree.

**Approved by the owner**

- DEDR first, by spelling and meaning, then the Lexicon's printed origin, its asterisk, a Grantha letter.
- An entry with no origin at all, unstarred, up to page 506 of the main part: Tamil, citing the Lexicon.
- Words from other Dravidian languages have their own label.
- Unclear words go to the owner, listed by root, most used first.

**Rules added while building, for the owner to confirm**

1. *Same meaning* means that DEDR's gloss and the Lexicon's share a content word. If only a **later** meaning matches and the Lexicon prints a foreign origin for the entry, the entry is `unclear` for the compounds built on it. மணி is one: the Lexicon has "gem" from Sanskrit *maṇi*, DEDR 4672 has "bell". Looked up on its own, it is shown as two meanings (D-21).
2. An entry without an origin but with cognates in square brackets is Tamil. The Lexicon's preface says it gives these "for words of Dravidian origin". 383 entries rest on this alone.
3. Only certain and probable origins count. Doubtful ones and mere comparisons settle nothing.
4. A foreign root with a Tamil suffix or no second part stays foreign; a foreign and a Tamil (or other Dravidian) *word* together are a hybrid.
5. A reference without a homonym number means the only noun, or the only verb, of that spelling (preface, item 20). If several remain and disagree, the ones sharing the entry's meaning are tried, then it is asked.
6. A compound's later parts, which the Lexicon often leaves out, are read from its hyphens with the usual sandhi changes undone.
7. A word called Tamil in a printed origin but without an entry in either dictionary is taken as Tamil on that statement.

**Words the Lexicon does not list** are split into two listed words of at least four letters each (five without a joining letter), and labelled only if all such splits agree. Tested on 4,000 Lexicon compounds, this settled a quarter of them, and 96% of those agreed with the pipeline's own label. On words that are not compounds it rarely applies, but when it does it is wrong about one time in four. So these results carry the note "not listed: split into listed words".

**Result on all 117,804 entries.** These are counts, not accuracy; accuracy needs the owner's test set.

| Label | Entries | Prototype |
| --- | --- | --- |
| Tamil | 41,072 | 23,906 |
| Foreign | 38,511 | 37,729 |
| Hybrid | 11,570 | 7,497 |
| Foreign or hybrid | 1,009 | 558 |
| Other Dravidian | 558 | 474 |
| Unclear | 25,084 (21%) | 47,640 (40%) |

The 300 most used queue items settle about 6,500 of the 26,000 unsettled entries on their own.

`check` marks 1,566 settled entries where DEDR has the spelling with a different meaning (`GET /origin/checks`).

**Reviews** are appended to `data/reviews/origin.jsonl` with a reason, a reviewer and a date, and overrule both dictionaries. The last one on an item counts; `unclear` withdraws it. A review of a `part:` or `which:` item applies to every word waiting for it, so it is right only if the part is the same word in all of them.

The question of spellings with a settled and an unsettled meaning, once open here, is answered in D-21.

## D-18 Removing endings (2026-12-23)

`engine/verchol/endings.py` takes off case endings, plurals, clitics, verb endings and helper verbs, and accepts a result only if a dictionary lists it. Verbs must also suit the class the Lexicon prints (`-தல்` or `-த்தல்`). If several readings fit, the one that keeps most of the word wins; ties are all kept and decided as separate meanings. ThamizhiMorph is still asked first where foma is installed. Its guessing model is no longer used, because it cuts words at random (சமத்துவ → சமத்து).

Measured on 1,000 different words from the corrected Tamil sentences in the package `tamilinayavaani` 0.14, none of them used while writing the rules. 109 are listed as they stand. Of the rest, this many were traced to a listed word:

| Tool | Words | Same stem as ThamizhiMorph, where both answer |
| --- | --- | --- |
| ThamizhiMorph | 151 | |
| Snowball Tamil stemmer 3.2.1 | 394 | 70 of 96 |
| `endings.py` | 488 | 122 of 132 |
| ThamizhiMorph, then `endings.py` | 507 | |

Tracing a word is not the same as tracing it correctly. ThamizhiMorph is not a judge either, only a second opinion. The correct share needs the owner's test set.

Labels for the same 1,000 words: 374 Tamil, 102 foreign, 15 hybrid, 2 other, 507 unclear. Of the unclear ones, 364 are in neither dictionary (long compounds, names, recent loans) and 126 depend on the meaning.

## D-19 The Tamil Etymological Dictionary is shown, not used (2026-12-23)

The Government of Tamil Nadu's செந்தமிழ்ச் சொற்பிறப்பியல் பேரகரமுதலி answers through https://sorkuvai.tn.gov.in, which has a daily search limit. The review page asks for one word at a time, when the reviewer presses the button, and keeps the answer in `data/sorkuvai/sorkuvai.jsonl`.

It gives origins for many roots the other two leave open. But it also derives from Tamil roots words that the Lexicon calls loans: மூலம் from முல், மணி "gem" from முல், பூசை "worship" from பூசு. Letting it decide would turn many loans into Tamil words, so it changes no label. **Open, for the owner:** its rank among the sources.

## D-20 English Wiktionary is the third source (2026-12-24)

Approved by the owner: it decides where DEDR and the Lexicon leave a word open. `data/wiktionary/wiktionary.jsonl`, 11,805 entries, 3,517 of them with an origin marked by the editors. Unlike the Tamil Etymological Dictionary it does not lean to either side: where it and this pipeline both settled a spelling (about 1,600), they agreed on about 97%.

- Used only for the same meaning: the first meanings of the two entries must share a content word. Later ones do not count, because Wiktionary often lists the meanings of several Lexicon words under one origin ("pot" and "lotus" for சட்டி).
- Settles nothing if the text hedges, if the word is built from parts, if only Old Tamil is named, or if both a Dravidian root and a loan are named.
- Never makes a word Tamil that the Lexicon stars or that has a Grantha letter.
- A word in neither dictionary is looked up in it, with endings removed. These are mostly recent loans.

354 Lexicon entries rest on it, directly or through a root.

## D-21 The label belongs to the meaning (2026-12-24)

The owner: "a word can be Tamil based on the meaning and its usage, sometimes the same Tamil word will be from Sanskrit if it's used in a different meaning/context."

- **`by_meaning`** ("depends on the meaning") is the label of a spelling whose settled meanings have different origins: பூசை "cat" is Tamil, "worship" is from Sanskrit. It was `unclear` before, as if nothing were known. 1,532 spellings have it. The meanings are always listed with their own labels and sources.
- **One entry, two origins.** 91 Lexicon entries hold a loan and a DEDR word together: மணி "gem" and "bell", வாரம் "days of the week" and "lease of land". On their own they are shown as two meanings. For a compound built on one, the owner still decides which it is.
- **A rarer unclear meaning no longer holds a word back** (approved by the owner): கடல் is Tamil, with the note that another meaning is unclear. But if the *main* meaning is the unclear one, the word stays `unclear`. Otherwise "uselessness" would decide for அவன் "he". The main meaning is Wiktionary's first, or else the first entry in the Lexicon. This holds back about 500 spellings, ஒரு among them, because the Lexicon lists ஒரு¹ "sheep" first.

Which meaning a text uses is not worked out. The extension marks such words in amber and lists the meanings.

| | Lexicon entries | 1,000 words of D-18 |
| --- | --- | --- |
| Tamil | 41,171 | 425 |
| Foreign | 38,609 | 112 |
| Hybrid | 11,703 | 15 |
| Foreign or hybrid | 989 | 4 |
| Other Dravidian | 558 | 2 |
| Depends on the meaning | (entries are single words) | 58 |
| Unclear | 24,774 | 384 (before: 507) |

**Open, for the owner**

1. An unstarred word up to page 506 counts as Tamil, but the editors missed some loans: அலவாங்கு is from Portuguese *alavanca* in Wiktionary.

## D-22 Grantha words that the sources call Tamil go to the owner (2026-12-24)

45 Lexicon entries have a Grantha letter, yet the sources lead to Tamil. The owner asked to review them. 44 of them are `unclear` until then, with the evidence shown, on their own page of the review tool (`#grantha`, `GET /origin/grantha`). 31 questions settle all 44, because a compound follows its root: ஜல்லிக்கட்டு follows ஜல்லி.

What they rest on differs, so one rule for all would be wrong:

- a DEDR word, usually the same word written without the Grantha letter: ஜாடை is சாடை (DEDR 2442), ஜாண் is சாண் (DEDR 2444);
- only related words in other Dravidian languages, printed in the Lexicon: பொக்கிஷம், பஜ்ஜி.

Five more words built on these wait with them, among them பொக்கசம் and முக்காரம்³. The totals in D-21 change to 41,121 Tamil, 38,610 foreign, 11,701 hybrid and 24,825 unclear.

**Corrected:** the 45th, ஒர்லோஸ்கட்டை "clock", was Tamil only through a mistake. The Lexicon's brackets there hold French and Portuguese words, which were counted as Dravidian cognates. Only Dravidian languages count now, so it is foreign by its Grantha letter. குசை³ and பில்லடை, each resting on an Urdu word alone, became unclear.

## D-23 The review page online is a snapshot (2026-12-24)

The owner asked for the page on Netlify's free plan. Netlify functions are JavaScript, TypeScript or Go, so the engine cannot run there. The build runs the same engine once and writes all results as files (about 120 MB); no rule that decides an origin is written a second time in JavaScript (D-24 has the one exception, for merging meanings).

- Decisions are kept in Netlify Blobs, append-only, in the format of `data/reviews/origin.jsonl`. Each build reads them first. `scripts/pull_reviews.py` copies them into the repository, which stays the permanent record.
- The page is public. Saving needs a passphrase, because a decision changes labels.
- The build does not use ThamizhiMorph, so a listed word that could also be an inflected form shows only its own entry: பயில்வான் shows "wrestler" but not the verb பயில்.

## D-24 Checking a whole text, also online (2026-12-24)

The owner asked for a text area that shows the loanwords of a pasted paragraph. The review page has it as "Check a text". It became an empty page to type or paste on, in the manner of Notion, also at the owner's request: words are underlined while the text is written, and a click on one opens a small box with its origin. A word is underlined only once it is finished or typing pauses. It is now called "Notepad" and is the front page; the review pages are behind the settings button. The page for looking up one word is gone, because the notepad does the same.

- With the engine it uses `POST /origin/words`, like the extension.
- Online the browser removes endings itself, in `netlify/words.js`. The lists and patterns are exported from `endings.py` at build time; the control flow and the rule for several meanings (D-21) are written again there, and `test_site.py` checks that both give the same. The pasted text is not sent anywhere.
- Compared with the engine without ThamizhiMorph: the same label for 8,000 of 8,000 listed words and 979 of 1,000 words of running text. The other 21 were unlisted compounds, which the browser did not split at first (it does since D-26).
- "Unclear" is marked too, because a word that no source settles is not shown to be Tamil.

## D-25 Letters no Tamil word begins with, and Sanskrit prefixes (2026-12-24)

The owner's rule: a word that begins with a letter no Tamil word begins with is a loan. The letters are ட, ர, ல, ய (except யா-, and endings such as யின் and யை) and வோ.

- It comes last. DEDR, the Lexicon and Wiktionary decide first, because spoken Tamil drops a vowel: ரெண்டு is இரண்டு, ரொம்ப is நிரம்ப. All 41,121 Tamil labels stayed.
- Left unclear: sounds (டமாரெனல்), calls of one letter (லே), a word that a Tamil one with இ, உ or அ stands beside (ரக்கை, இறக்கை), and unlisted forms of one or two letters, mostly endings after Latin letters ("BBCயும்").
- வு, வூ and வொ are not used, because spoken Tamil has them: வுடு is விடு.
- The label says foreign without a language. Telugu and Kannada have words with these letters, so "foreign" can also mean a Dravidian neighbour here.
- ழ, ள, ற, ன, ண and ங begin no loans in the Lexicon either, only the letters' own names. ச, சை and சௌ, which old Tamil avoids too, begin many Tamil words today.

**Prefixes are a hint, not a label.** The owner proposed உப, பிர, அபி, அவ and சௌ. The review page shows a hint for the prefixes where at least 98% of the settled words are foreign or hybrid: உப, அபி, பிரதி, நிர், நிஷ், துஷ், அப, சக, சத், மகா, ஏக, தேவ, யோ, வியா, லோ. பிர (பிரண்டை), அவ (அவரை) and சௌ (சௌடு) have too many Tamil words.

Of the unclear entries, 117 became foreign and 5 hybrid. Totals: 41,121 Tamil, 38,727 foreign, 11,706 hybrid, 24,703 unclear.

## D-26 Joined words, and how the notepad marks them (2026-12-24)

The owner checked an essay of 272 words and asked why plain words such as தொடங்கவிருக்கிறது, இன்னொரு and சிறிய were unclear. The dictionaries list their stems, but Verchol did not find them. Unclear words in that essay went from 24% to 7% online.

**Endings** (`endings.py`, `netlify/words.js`). As in D-18, a result counts only if a dictionary lists it.

- Words of grammar written together with the word before come off: போல, போது, வரை, பின், என்று, என, எல்லாம், இல்லை, அல்ல, அற்ற, ஒரு and a few more, and the question ending -ஆ.
- இரு and உள் are helper verbs after every past stem and after an infinitive: அமர்ந்திருக்கிறது, தொடங்கவிருக்கிறது.
- அ, இ and எ with a doubled consonant come off a noun: எப்பொருள் is பொருள்.
- Forms of the pronouns: அதன் and அவற்று are அது; so with இது and எது. இன்னொரு is இன்னும் + ஒரு (confirmed by the owner).
- Fewer wrong stems. -உ is lost only before a vowel, what stands before a helper verb is a verb if one is listed, and a listed word gets no -உ added: தானே is தான், no longer தானு "air"; கோத்துக்கொண்டு is கோ-, no longer கோத்து "cantonment".

These rules were written on that essay, so its 7% says little about other texts. On 4,000 other words, from the files of `tamilinayavaani` 0.14 (many of them fragments), unclear ones went from 2,563 to 2,525. Listed words are not touched, so the totals in D-25 stand.

**Online** the browser now also splits compounds (மழைக்காலம் is a hybrid of மழை and காலம்) and knows the words that only DEDR lists (சிறிய). Same label as the engine for all of the essay and for 4,349 of 4,359 other words.

**Marks.** The owner proposed red for foreign, yellow for hybrid, an underline for "depends on the meaning" and dots for unclear. Built on that:

- A fill means that the word came from elsewhere, a line that its origin is open. A hybrid has both a fill and a line, so no two types differ in colour alone.
- "Depends on the meaning" is violet and thin. It was amber, too close to the new yellow, and it falls on very common words such as அவை.
- The names below the text carry the same marks, so they are the key.
- `foreign_or_hybrid` counts and looks as foreign in the notepad. Only the Lexicon's asterisk stands behind it, which does not say whether all of the word is foreign. The word's box says "Foreign, fully or partly". The label itself is unchanged.

## D-27 Pavanar's school beside words from Sanskrit (2026-12-24)

The owner asked to show, for each word labelled as Sanskrit, what the school of Devaneya Pavanar thinks of it. Its dictionary is the one of D-19. The box of a word in the notepad now has its answer, in one line at the top and in full below. **It changed no label then; since D-29 it can make a loan contested.**

The dictionary prints a derivation, not a verdict. `view()` in `page/sorkuvai.js` sorts them by their printed form:

| Printed | Shown as |
| --- | --- |
| Skt. stuti → த. துதி | A loan too |
| த. தளம் → வ. தல | Tamil, and lent to Sanskrit |
| முகு → முகம் | Tamil |
| no derivation, or none of these forms | the text alone, or "No origin given" |

- The derivation is always quoted, so a wrong reading can be seen. Entries that share a word with the Lexicon's meaning come first; the others are behind a button.
- Of a hybrid, only the parts from Sanskrit are looked up.
- "No entry online" is not agreement. Its site has no etymology for காலம், காலை or சூரியன், for example.
- 31,911 spellings are labelled foreign from Sanskrit, and the site has a daily limit, so it is not copied as a whole. `data/sorkuvai/sorkuvai.jsonl` keeps common words. For the others the browser asks the site when a word is clicked, which the site allows (`Access-Control-Allow-Origin: *`). Only that word is sent, never the text, and the notepad says so.

## D-28 All sources side by side (2026-12-24)

The owner asked to see every source with its own argument, for words such as படம்: the Lexicon has it from Sanskrit *paṭa*, Pavanar's school from பட்டம், Wiktionary from படை. The box of a loan now also shows what Wiktionary says where it did not decide, if it shares any meaning with the Lexicon's entry. It is marked as not having decided, and the order of the sources (D-17, D-20) stays.

## D-29 Contested (2026-12-24)

The owner asked for a label "Contested" for words such as படம், with all sources and their arguments. They first chose to require a second source, then: "I think we can take paavanar school proof as enough for contested type". So:

- **A loan is contested if the Tamil Etymological Dictionary derives the same meaning from Tamil**, "lent to Sanskrit" included. This replaces "it still changes no label" in D-19 and D-27.
- The same meaning: a word in common with the Lexicon's first meaning, or at least half of the words with a later one. "Mother's breast milk" is not அமுதம் "ambrosia".
- Not enough: no printed derivation (மேகம் "cloud"); only naming the parts ("குரு + நாடி"); starting from a loan that the school does not derive from Tamil itself; or the dictionary calling it a loan in that meaning.
- The box has two sides, "Foreign" and "Tamil", each with its sources. Wiktionary stands on the side it takes. It counts for Tamil only if it names Proto-Dravidian or a word that is no loan itself, not for அனுபவி from அனுபவம்.
- A spelling is contested if its **main** meaning is; otherwise D-21 decides. A word that only refers to another ("see") follows it.
- **The owner's review wins.** Compounds, the queue and the counts of D-17 still rest on the label before this one, so மழைக்காலம் and the like do not change.
- Words that DEDR gives as Dravidian stay Tamil, also where the Lexicon says Sanskrit: DEDR comes first (D-17).
- Of 2,530 words with a kept answer, 377 are contested. Asked were words that common texts or Wiktionary have.
- Online, a word whose answer is not in `data/sorkuvai/` is marked foreign until someone clicks it. Its site is then asked, and the word turns contested on that page. `contest()` in `page/sorkuvai.js` does this; it is a little stricter than `OriginEngine._contest`.

## D-30 "The same" in DEDR (2026-12-24)

DEDR prints "id." where a form means the same as the one before. In some entries no Tamil form then has a meaning of its own: வெந்தயம் in 5072, whose "fenugreek" stands with the Telugu forms. The engine found no meaning and passed over DEDR. It now takes the meaning of the whole entry in that case, and the evidence says "id. (as Telugu menti: ...)".

Matched by spelling and meaning as before (D-17), 96 entries changed: 59 were unclear and are Tamil now, with their compounds (நெருநல் "yesterday", மருது, கழங்கு), and about 30 were foreign or hybrid and are Tamil (வெந்தயம், ஆமணக்கு, எருக்கு).

## D-31 Everyday words, and the usual meaning (2026-12-24)

Tested on 2,036 long articles and chapters of Tamil Wikipedia and Wikisource (2.7 million words; kept out of the repository), a quarter of the words were unclear, among them ஒரு, அவன், என்றார் and எப்படி. The owner asked to start with these and with wrong picks such as தமிழர் "tumbler". No label rule changed.

**Extraction.** `extract_mtl.py` did not know the parts of speech "interrog. pron.", "pple.", "fin. v." and others, and lost the origin printed after them (யார், எது, எந்த, எப்படி, ஆகிய, கொண்ட, இல்லை). An "id." after such an entry then pointed to the wrong word. The affected pages were read again: 101 entries corrected, all others are as before.

**Forms** (`endings.py`, `netlify/words.js`). As in D-18, a result counts only if a dictionary lists it.

- Short verbs, as whole words: என்றார், போய்விட்டது, ஆயிற்று, உள்ளனர், சொன்னார், கண்டார்; ஏதோ, அதே.
- கேட்க and நிற்கும் are கேள் and நில்; -ங்கள் of requests comes off (சொல்லுங்கள்); உங்களுக்கு is நீங்கள்.
- -ஆகும் and -ஆயிற்று after a noun: ஒன்றாகும், அதிகமாயிற்று.
- -அர், -அர்கள் is -அன், if the -அர் form is not listed itself: வீரர்கள் is வீரன், மலர்கள் stays மலர்.
- Only if nothing else fits, a noun that lost its last letter before another: உலக is உலகம், சோழ is சோழன், நாட்டு is நாடு, இந்திய is இந்தியா.

| Words of these texts | before | forms and extraction | with the list below |
| --- | --- | --- | --- |
| Tamil | 55.0% | 58.4% | 63.9% |
| unclear | 25.1% | 19.3% | 16.9% |
| depends on the meaning | 6.0% | 6.5% | 3.4% |
| foreign | 10.6% | 12.0% | 12.1% |

These are shares of words with a label, not of correct labels.

**The usual meaning.** `data/usual/usual.jsonl` names, for 50 spellings, the Lexicon entry that people usually mean: ஒரு "one", not "sheep"; கூறி from கூறு "say", not a fish. Its label then decides alone, also for inflected forms. The other meanings stay in the word's box. The list says which meaning is usual, never where a word is from.

**A line counts only when `confirmed` has a date. The owner confirmed all 50 on 2026-12-25**, and with them six roots as Tamil, now in `data/reviews/origin.jsonl`: `which:அ` ("that", in அவன், அவள்), `which:நாம்`, `which:தாம்`, `which:பத்து` ("ten"), `which:உள்` ("inside") and `part:pōtu` ("time", in இப்போது). The last column of the table counts both.

## D-32 Who says what: the word box, and a page for each word (2026-12-25)

The owner asked for a clearer box, with ஆயுதம் as the example: from Sanskrit for the main sources, Tamil for Pavanar's school, and a link to a fuller page in a new tab.

- **The box** has one block for each side: the label, the derivation as a row of steps, the names of the sources. Other entries of the spelling follow in one line each. A word whose label depends on the meaning shows its meanings instead.
- **The page** is `#word/ஆயுதம்`. It quotes every source in full, also the argument that the Tamil Etymological Dictionary prints after a derivation, and says what each source is. Only the boxes link to it, since the owner removed the page to look up a word.
- The steps are only those that are printed. `chain()` in `page/sorkuvai.js` takes the last row of arrows that ends in the word. If none does, the text is quoted.

**The example was wrong before.** ஆயுதம் was "Foreign", with "Pavanar's school: Tamil" on the strength of ஆய் → ஆயுதம், which is an acacia tree in that dictionary. For the weapon it says "see ஆய்தம்2", and there: "weapon, arms", ஆ → ஆய் → ஆய்தம், with an argument that Sanskrit *āyudha* is a changed form of it. So the reading of that dictionary (D-27, D-29) now does three more things:

- It follows "see" where an entry prints nothing else.
- It keeps the later meanings of an entry, and English that stands in one line with Tamil. A later meaning makes a loan contested if at least half of its words are in the Lexicon's first meaning. The meaning that matched is the one quoted.
- "வெகு → வெகு-த்தல்" and "கருடன்1 → கருடன்2" lead from a word to itself, so they are no origin.

Of the words with a kept answer, 406 are contested, 376 before. Among the new ones: ஆயுதம், ஒட்டகம், உதகம், கம்பளம், தேசம், ஆரம்பம், அதிகாரம், கருடன். The box no longer says that the school calls a word Tamil when it only does so for another meaning.

## D-33 உருவாகிறது: verbs as they are said, and answers kept for a day (2026-12-25)

The owner saw உருவாகிறது "divided as uruva + thal, which is a wrong way to dissect the word". Four things were wrong.

- **Shown wrongly.** The Lexicon prints a verb as its stem with -தல் or -த்தல் (உருவா-தல்). That is how a dictionary lists it, not how it is built. The word box and the word page now show the verb as it is said (உருவாகு, இரு, பேசு) and its parts with their meanings: உரு "form" + ஆகு "to come into existence". The Lexicon's own form stays only where its entry is cited. The review pages are unchanged.
- **Not recognised.** உருவாகி, உருவான, உருவானது and உருவாகும் were read as உரு or உருவு "to unsheathe". The endings of ஆகு now lead to a listed verb built with it. ஆக, ஆன and ஆகும் also mean "as", "being" and "is", so they stay with the noun (காலமாக, அழகான) except for உருவாகு, உண்டாகு, உள்ளாகு and வெளியாகு. உருவாக்கம் leads to உருவாக்கு.
- **The last part of a verb is a verb.** In "உண்டு + ஆ" the ஆ is ஆகு, not ஆ "cow". உண்டாகு and உண்டாக்கு were unclear for that reason alone and are now Tamil.
- **One part, two origins.** The Lexicon prints உருவா-தல் as "rūpa + …", so it was a hybrid, although உரு "form" on its own was Tamil by DEDR 657. "DEDR first" (D-17) now holds for the first part of a compound too. It applies only if the Lexicon has the word before its own first hyphen from the same foreign form, DEDR has that word with the same meaning, and no other part is a loan (then the whole may have been borrowed as it stands). 49 Lexicon entries go from hybrid to Tamil, 25 of them not built on உரு: compounds of அரக்கு, அரசு, அனல், ஆமணக்கு, ஈழம், துளசி and others. Confirmed by the owner on 2026-12-26 ("Keep them Tamil"). The Lexicon's *rūpa* stays printed beside it.

On 2.7 million words of running text: Tamil 63.9 → 64.1 percent, unclear 16.9 → 16.8, hybrid 0.85 → 0.77, the others unchanged. Known to be still wrong: உருமேனியா (Romania) is read as உருமேனி, now Tamil and before a hybrid, and உருவாக்கிட is not recognised.

**Kept for a day.** What sorkuvai.tn.gov.in answers is kept in the reader's browser for 24 hours, at most 500 words. A loan that comes up again is not asked for again, also after a reload or in the new tab of the full explanation. Failures and "Limit Exceeded" are not kept. It is `localStorage` and not `sessionStorage` because the latter is not shared with a new tab. The local engine already kept its answers in `data/sorkuvai/`.

## D-34 "Sorkuvai" in place of "Pavanar's school" (2026-12-26)

The owner asked for a proper name, such as "Sorkuvai.tn". The page and the engine's answers now call this source **Sorkuvai**, after the site it is read from, as the other sources go by their names. Not "Sorkuvai.tn", since that reads as a web address and the real one is sorkuvai.tn.gov.in. That it follows Devaneya Pavanar stays in the description of the source on the word page. Earlier decisions keep the old wording.

## D-35 பெருமிதம்: the whole word, and all its meanings (2026-12-26)

The owner showed பெருமிதம் as a wrong answer. It read "Maximum limit", hybrid of பெருமை and Sanskrit *mita*, with Sorkuvai only on மிதம்.

- **The split is Verchol's reading, and now says so.** The Lexicon prints "peru-mitam, < பெரு-மை +" and leaves the second part out. Verchol takes it from the hyphen: மிதம், the only word of that spelling, from *mita*. A note on the word page tells this.
- **Sorkuvai is asked about the whole word too**, not only about its parts from Sanskrit.
- **A word that is partly a loan can be contested**, if Sorkuvai derives it as a whole from Tamil, in the same meaning: பெரு(மை) → பெருமிதம். This extends D-29. Not enough: "திரு + மலை → திருமலை", which only names the parts, and a derivation of one part. The sides are then "Hybrid" and "Tamil". Seven entries change: பெருமிதம், வட்டாரம், மண்டலம்¹, மண்டபம்², இளந்தாரி, ஆதி² and உரு⁵-த்தல் "to increase". A word that only refers to a contested one (மாரியம்மன், "see மாரி") does not follow it, because it only has it as a part. The kept answers include 153 of the 1,086 such words in the texts of D-31; the others are asked when someone clicks them. Compounds built on a contested word do not change, as in D-29. Confirmed by the owner on 2026-12-28 ("Keep them Contested").
- **All meanings of an entry are shown.** The first stays in front unless a line of `usual.jsonl` names another in `"sense"`. For பெருமிதம் it is "Joy", உள்ளக்களிப்பு, which the owner named. This changes only what is shown first, no label.
- **"Joy" was missing.** `extract_mtl.py` dropped later meanings of three letters ("Sun", "Owl", "Sin"): 19 of 1,968 entries on 70 pages, so about 1 in 100. The script is corrected. The data is corrected for பெருமிதம் only, since the raw pages are not kept: to do with the next full download.

**பெரும் + இதம்**, the reading the owner sent, is printed in none of the sources here. It would not settle the origin either: the Lexicon has இதம் "agreeable" from Sanskrit *hita*, Sorkuvai has it from Tamil இல். The word also stands in the Tolkāppiyam and the Kural (431, 979), where the Lexicon gives "greatness" and "pride".

## D-36 The printed DEDR beside the online one (2026-12-28)

The owner supplied a scan of the printed second edition (1984). It has no text layer, so it serves to check single entries, not to replace the data. The scan itself is not in the repository.

- **Groups missing online** are copied from the book by hand, in `PRINTED` of `extract_dedr.py`: 1119 (p. 105), 3993 (p. 355), 4055 (p. 361) and 4453 (p. 394). They carry `"print_only": true` and the page in place of an address, and the evidence says "printed edition". கடலாடி stays unclear: DEDR 1119 gives *Achyranthes aspera*, the Lexicon only "a plant growing in hedges and thickets" with a reference.
- **பாசம் has two origins, its compounds one.** 4055, பாசம் "eye of a needle, sewing, thread", matches late meanings of the Lexicon's பாசம்² "cord", from Sanskrit *pāśa*. பாசம்² now shows both. For the 15 compounds and derivatives (பாசக்கயிறு, நாகபாசம், பாசவினை...) the owner decided on 2026-12-28: "Keep it Sanskrit". They keep the labels they had.
- **A review of a word with two origins** now says which of the two the words built on it mean. The word itself still shows both, each with its source. Before, the review would have hidden one of them.
- **Letters missing online.** The online edition gives some letters only by a code of its own font, kept as `�` until now. The book shows them: θ (Toda), δ (Tamil of Tirunelveli: *cavaδi*, *poṛaδi*, *paδaval*, *miδuku*), ɛ (Kannada dialects), γ, and Greek τράππαγα in 3414. θ was checked in seven entries, the others in every place. No `�` is left.
- **"uruvam = uru n."** (657) had left uruvam with the meaning "n". It is now "= uru n", shown with the meaning of uru.

The data was rebuilt from all 514 online pages on 2026-12-28. Besides these points nothing differs from the first extraction. No label changes, except that பாசம்² has its second meaning.
