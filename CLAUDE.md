# CLAUDE.md

Project context for Claude Code. Read this before changing anything.

## What Verchol is

Verchol (வேர்ச்சொல், "root word") is a root-first etymological engine for Tamil. It splits a word into root + suffixes, scores five gates of evidence that the word is native Dravidian or borrowed from Indo-Aryan (Sanskrit, Pali), tags it, and sends uncertain words to a human review queue. A Chrome extension (`extension/`) marks foreign and hybrid words on Tamil web pages, asking the engine.

The owner, Vithu, is a frontend lead (React/Next.js/TypeScript) and a native Tamil speaker. He makes the linguistic calls; code changes must never make them silently.

## Commands

```bash
cd engine
verchol origin எலிப்பாஷாணம்                       # Tamil, foreign or hybrid, and which source says so
verchol serve                                     # engine and review page on http://127.0.0.1:8000
python ../scripts/build_site.py ../dist            # the review page as plain files, for Netlify (D-23)
verchol queue --top 30                            # roots that settle the most unclear words
pip install -e ".[dev]"
pytest                                            # all tests must pass after every change
verchol evaluate ../data/seed/benchmarks.jsonl    # prints tag/score/queue per word
verchol ingest <file.jsonl> --db verchol.db
verchol export-cypher --db verchol.db
VERCHOL_DB=verchol.db uvicorn verchol.api:app --reload
# add --dedr ../data/dedr (CLI) or VERCHOL_DEDR (API) to look up cognates in DEDR (D-12)
# add --mtl ../data/mtl (CLI) or VERCHOL_MTL (API) for the Madras Tamil Lexicon's opinion, scores unchanged (D-14)
```

## Code map

- `engine/verchol/models.py`: types. Evidence inputs (`LexemeEvidence`, `Hypothesis`, `IAForm`…) are separate from results (`GateScores`, `Evaluation`).
- `gates.py`: evidence to discrete gate scores. `classify.py`: weighted score, tie-breakers, edge cases, routing.
- `config.py`: weights and thresholds from the theory brief v1.2. `neutral_mode` flag.
- `dedr.py`, `translit.py`: Tier A cognate lookup in `data/dedr/` (D-12). `mtl.py`: Lexicon report for Gates 1 and 5 (D-14).
- `origin.py`: Tamil/foreign/hybrid pipeline, DEDR first, then the Lexicon, then Wiktionary (`wiktionary.py`), then the first letter (D-25), always by meaning (D-16, D-17, D-20, D-21). Separate from the gates. `reviews.py`: the owner's decisions, append-only in `data/reviews/origin.jsonl`. `endings.py`: removes endings, accepting only listed stems (D-18, D-26). `morph.py`: ThamizhiMorph, used first where foma is installed. `sorkuvai.py`: Tamil Etymological Dictionary (Pavanar's school), called Sorkuvai on the page (D-34); a loan, or a partly foreign word, that it derives from Tamil is labelled `contested` (D-27, D-29, D-35), nothing else rests on it; `page/sorkuvai.js` reads its answers in the browser, change the two together. `data/usual/usual.jsonl`: the meaning people usually mean by a spelling; a line counts only once the owner has confirmed it (D-31).
- `page/`: the notepad, a page for each word (`#word/…`, D-32, D-33) and the review pages, plain HTML, CSS and JavaScript without a build step, on the `/origin/*` endpoints. Online (D-23): `scripts/build_site.py` writes the results as files, `netlify/snapshot.js` answers in place of the engine, `netlify/words.js` removes endings and splits compounds there (D-24, D-26; change it together with `endings.py` and `OriginEngine._splits`), `netlify/functions/reviews.mjs` keeps decisions (`npm test`).
- `store.py`: SQLite property graph (`schema.sql`), overrides log, review workflow. `api.py`: FastAPI. `cypher.py`, `cli.py`.
- `engine/cypher/`: Neo4j schema and queue query templates. Keep them in step with `store.py`.
- `data/seed/benchmarks.jsonl`: the six benchmark words. `docs/DECISIONS.md`: every rule the brief left open.

## Rules that are deliberate. Do not "fix" them

1. **Gates decide the tag and queue; the 0–5 score is confidence only.** The brief's score bands conflict with its own benchmarks (D-02).
2. **Neutral mode is on by default.** A word passing G1+G2 whose form is explained by an IA word with a clear PIE root is `CONTESTED_ORIGIN` in Queue A, not native. `--literal` restores the brief's TB-01 (D-01).
3. **Rules emit only discrete gate values.** Reviewer overrides must use the same discrete values, need a reason, and are append-only (D-04).
4. **Tier B for a bare word follows Tier A** (D-05). **A reviewer's CONTESTED lock beats the engine**: re-evaluation must not clear it.
5. **Every piece of evidence carries a citation.** Never invent cognate forms, DEDR numbers, attestation or PIE status. Leave a field empty and flag it instead.
6. Benchmarks TC-01…TC-06 must keep their tags, queues and scores (5.00, 4.89, 4.65 exact). If a change moves one, stop and explain why rather than editing the test.

If a new rule from Vithu conflicts with one of these, update `docs/DECISIONS.md` in the same change.

## Data

All dictionaries and tools are treated as usable without permission (owner's decision, 2026-11-29). Full extraction into `data/` is fine.

- DEDR (Burrow & Emeneau, 2nd ed.): https://dsal.uchicago.edu/dictionaries/burrow/
- Madras Tamil Lexicon: https://dsal.uchicago.edu/dictionaries/tamil-lex/, also digitized at https://www.sanskrit-lexicon.uni-koeln.de/tamildictionaries/
- Tamil etymological dictionary and glossaries: https://sorkuvai.tn.gov.in
- English Wiktionary, Tamil part: https://kaikki.org/dictionary/Tamil/, reduced with `scripts/extract_wiktionary.py`
- ThamizhiMorph (Apache-2.0): https://github.com/sarves/thamizhi-morph. Inflections only. It got about 51% of roots right on news text in an earlier spike.

Store each source as JSONL under `data/<source>/`, one record per entry, with the entry id and URL so every gate input can cite it. Keep raw downloads out of git if they are large. Commit the extraction script and a small sample instead.

## Next tasks, in order

`docs/PLAN.md` is approved and comes first: the word pipeline (`origin.py`, D-17), the review page (`engine/verchol/page/`) and a first extension (`extension/`) are built. Next: accuracy on Vithu's test set.

1. ~~**DEDR extraction**~~ Done: `data/dedr/dedr.jsonl`, rebuilt with `scripts/fetch_dsal.py dedr` then `scripts/extract_dedr.py`. Tier A looks cognates up by root (D-12, D-13).
2. ~~**MTL extraction**~~ Done: `data/mtl/mtl.jsonl`, rebuilt with `scripts/fetch_dsal.py mtl` then `scripts/extract_mtl.py`. Reported, not scored (D-14).
3. **Root/suffix candidate generator**: ThamizhiMorph to strip inflections, then reverse-புணர்ச்சி rules for derivational suffixes (-அணி, -அணை, -அல், -ஐ…), producing ranked hypotheses for review.
4. ~~**Review UI**~~ Done: `verchol serve`.
5. ~~**Extension**: Manifest V3, on-demand analysis, CSS Custom Highlight API, reading tags from the engine.~~ First version done.
6. **Tamil words for loanwords**: later, not started. Sources, first count and open decisions are at the end of `docs/PLAN.md`.
7. **A language model** that picks the meaning from the sentence and splits long words, never the origin: later, not started, needs Vithu's test set of 200 sentences first. Also at the end of `docs/PLAN.md`.

Vithu is separately checking the benchmarks against DEDR/MTL and labelling a 30–50 word test set of unseen words, including productive Sanskrit loans like காலம் and உலகம். When that set lands, add it as a test and report precision and recall. Do not tune rules to make it pass without his say.

## Conventions

- Python 3.11+, type hints, `Decimal` for all scores (exact rounding: 4.8875 must show 4.89).
- Small commits with clear messages. Run `pytest` before each commit.
- Ask before pushing, force-pushing, or deleting data.
