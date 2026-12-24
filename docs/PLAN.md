# Pipeline plan

Status: **approved by the owner, 2026-12-23**, with the four proposals as written. Everything in the order of work is built except item 3, which waits for the test set; the exact rules are in D-17. The trial figures below are the prototype's and are kept for comparison.

## Goal

For any Tamil word: is it **Tamil**, **foreign** or **hybrid**, and **which source says so**?

## What we have

| Source | Entries | Good for |
| --- | --- | --- |
| DEDR | 5,626 groups | Saying a root is Dravidian. Now with meanings and its 793 notes on Indo-Aryan. An appendix lists 61 non-Dravidian groups. |
| Madras Tamil Lexicon | 117,804, supplement included | Printed origins, the parts of a compound, an asterisk on non-Tamil words (pages 1-506 only) |
| ThamizhiMorph | 8 models | Removing endings such as -கள், -இல். It does not split compounds. |

## Steps for one word

1. **Remove endings.** காலத்தில் → காலம்.
2. **Split compounds** at the Lexicon's own marks (*eli-p-pāṣāṇam*). For words it does not list, split into words the dictionaries know.
3. **Look up each part,** stopping at the first source that answers:
   1. DEDR, matched by spelling and meaning.
   2. The Lexicon's printed origin, followed back to the last root. காலமடை comes from காலம், which comes from Sanskrit.
   3. The Lexicon's asterisk.
   4. A Grantha letter (ஜ ஶ ஷ ஸ ஹ க்ஷ): foreign, language not claimed.
4. **Combine the parts.**
   - all Tamil: **Tamil**
   - all foreign: **foreign**, with the language if a source gives it
   - some of each: **hybrid**, showing each part
   - any part unsettled: **unclear**, to the owner's queue
5. **Show the source**: dictionary, entry, link, and the rule used. A new dictionary is one more step in the list.

## Trial run on all 117,804 Lexicon entries

A throwaway prototype, not checked against known answers yet.

| Result | Entries | Share |
| --- | --- | --- |
| Tamil | 23,906 | 20% |
| Foreign | 37,729 | 32% |
| Hybrid | 7,497 | 6% |
| Foreign or hybrid (asterisk only) | 558 | under 1% |
| From another Dravidian language | 474 | under 1% |
| Unclear | 47,640 | 40% |

- DEDR overrules the Lexicon's foreign origin for about 350 entries, such as மீன் "fish", அனல், ஈழம்.
- பூசை splits as it should: "cat" is Tamil (DEDR 4355), "worship" is foreign (Lexicon, *pūjā*).
- மணி "gem" comes out foreign: DEDR 4672 has only "bell".

**40% unclear is too much to review word by word, and most of it need not be:**

- About 17,700: the second part of a compound was not found or not settled. Better sandhi handling should settle many.
- About 8,800: the root's spelling has several words, and the Lexicon does not say which it means.
- About 7,800: the root is itself unclear. Many words share a root, so one answer settles them all. For compounds and derived words together, the 300 most used roots stand behind about half of the 18,000 entries whose first root is not settled.
- About 7,700: the Lexicon gives no origin at all.

So the review queue should list **roots, most used first**, not words.

## Decisions (all four proposals accepted)

1. **Words with no origin in the Lexicon.** Up to page 506 the editors starred every non-Tamil word, so an unstarred one is Tamil in their view (675 entries). Proposal: accept that, citing the Lexicon. After page 506 silence proves nothing, so those stay unclear.
2. **Words from Telugu, Kannada and other Dravidian languages.** Proposal: a label of their own, since they are neither Tamil nor Indo-Aryan.
3. **The five gates.** Proposal: keep them only as extra notes on unclear words. The new steps give the label.
4. **The benchmark பூசைகள்.** It expects "native", from the AI-written brief (பூ + செய்). The new steps say foreign, from the Lexicon. The benchmark stays as it is until the owner decides.

## Order of work

1. ~~Build steps 1-5 beside the gates, without changing any existing result.~~ Done.
2. ~~Improve compound splitting and matching by meaning.~~ Done: unclear went from 40% to 21%.
3. Measure against the owner's test set of 30-50 words. **Until that exists, no accuracy figure can be given.**
4. ~~Review page: roots by number of words, evidence from both dictionaries, one click to decide.~~ Done: `verchol serve`.
5. ~~Chrome extension: highlights by label, source shown on hover.~~ First version done: `extension/`.

## Later: suggest Tamil words for loanwords

Asked for by the owner on 2026-12-24. **Not started.** A click on a loanword in the notepad would also show Tamil words with the same meaning: சமுத்திரம் → கடல், விஷம் → நஞ்சு.

**Where the words come from.** Only from a source that can be cited, never made up.

1. English Wiktionary lists synonyms. `scripts/extract_wiktionary.py` leaves them out today.
2. New words such as பேருந்து for பஸ்: Wiktionary has some. The glossaries of sorkuvai.tn.gov.in may have more; not looked into yet.
3. The owner's own suggestions, kept append-only like the reviews.

**Every suggestion goes through the engine first,** because the lists mix in loanwords. For சூரியன், Wiktionary gives ஞாயிறு, கதிரவன் and பகலவன் (Tamil), but also ஆதித்தியன், உதயன் and பானு (foreign). For ஜன்னல் it gives only சாளரம், which the engine calls foreign too.

**First count, not checked by hand.** Of the 2,923 words in Wiktionary that the engine calls foreign or hybrid, 1,441 have a synonym, and 978 (33%) have one that the engine calls Tamil. So most loanwords would have no suggestion from this source alone.

**Decided by the owner, 2026-12-24:** only words that the engine calls Tamil are suggested. Unclear words such as பேருந்து and பெருங்கடல் are left out until a review settles them as Tamil.

**Still for the owner to decide:**

1. Are suggestions shown at once, or only after a review?
2. Does a click replace the word in the text? Endings would have to be carried over (சமுத்திரத்தில் → கடலில்), which the engine cannot do yet: it only removes them.

A synonym can fit one meaning and not another, so suggestions belong to a meaning, not to a spelling.

## Later: pick the meaning from the sentence

Asked for by the owner on 2026-12-24. **Not started.** A word that "depends on the meaning" (10% of the owner's essay) gets no single label, because Verchol does not know which meaning a sentence uses (D-21). A person, or a language model, can tell.

**How it would work.** A language model reads the sentence and picks one of the meanings the dictionaries list, or says "not sure". The dictionaries then say whether that meaning is Tamil or a loan. The model never decides an origin, because an origin needs a source that can be cited.

**First:** the owner labels a few paragraphs as a test set. Without it nobody can say whether a model beats the present rules.

**Still for the owner to decide:** which model, who pays for it, and that the text would then leave the browser, which it does not do today.
