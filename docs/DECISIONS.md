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

Entries 1119, 3993, 4055 and 4453 are absent from the online pages and so from the data. Five numbers misprinted online (such as 1287 for 2187) are corrected by their place in the sequence.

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

## D-16 Agreed direction for the pipeline (owner, 2026-12-23; not built yet)

To be detailed in the plan review. The five gates and the benchmarks stay as they are until then.

- **DEDR decides first, then the Madras Tamil Lexicon.** The Lexicon is used where DEDR has nothing. Reason: the Lexicon labels words foreign that DEDR lists as Dravidian. Found in the data: மீன் "fish" from Sanskrit *mīna* (DEDR 4885), அனல் (327), தூள் (3283), ஈழம் (549, 550).
- **Every decision names its source** (dictionary, entry, link), and more dictionaries can be added later.
- **Hybrid is its own label.** A word is split into its parts, each part is looked up, and a word with both a Tamil and a foreign part (எலிப்பாஷாணம்) is a hybrid, neither Tamil nor foreign.
- A Grantha letter marks a part as foreign, not as Sanskrit in particular.

This replaces "report only" in D-14 once it is built. A spelling shared by different words is matched by meaning, never by spelling alone: பூசை is in DEDR only as "cat" (4355), which says nothing about பூசை "worship". Where the meaning does not settle it, the word goes to the owner for review.
