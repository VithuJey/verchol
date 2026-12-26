# Verchol (வேர்ச்சொல்)

*"Root word"*

Verchol is an etymological engine for Tamil. For any word it answers: is it **Tamil, foreign or hybrid, and which source says so**? What the sources don't settle goes to a human reviewer.

It has three parts:

- **`engine/`**: the engine and its API (Python).
- **Review page**: for deciding what the dictionaries leave unclear. Plain HTML, CSS and JavaScript, served by the engine.
- **`extension/`**: a Chrome extension that marks foreign and hybrid words on Tamil web pages. See its [README](extension/README.md).

## How it decides

1. Remove endings: காலத்தில் → காலம்.
2. Split a compound into its parts: எலிப்பாஷாணம் → எலி + பாஷாணம்.
3. Look each part up, stopping at the first source that answers: DEDR (spelling and meaning), then the Madras Tamil Lexicon's printed origin and its asterisk on non-Tamil words, then Wiktionary, and last a Grantha letter.
4. Keep meanings apart: பூசை is Tamil as "cat" and Sanskrit as "worship", so its label is "depends on the meaning".
5. Combine: all Tamil, all foreign, or some of each (hybrid). If a part is unsettled, the word is unclear and its root joins the review queue.

```
$ verchol origin எலிப்பாஷாணம்
எலிப்பாஷாணம்: hybrid
  எலிப்பாஷாணம் "Ratsbane, white arsenic, Acidum arseniosum": hybrid [Sanskrit]
    parts: எலி¹ (tamil) + pāṣāṇam (foreign)
    Madras Tamil Lexicon எலிப்பாஷாணம்: probably from Tamil எலி¹ + …
    DEDR 833: eli: rat, bandicoot
    Madras Tamil Lexicon பாஷாணம்: from Sanskrit pāṣāṇa
```

(Links left out here.) The rules are in [D-17, D-20 and D-21](docs/DECISIONS.md). Accuracy has not been measured yet; that needs a test set of words with known answers.

## The five gates

An earlier, separate scoring of the same question, kept as extra notes on unclear words.

Each word is split into a root and suffixes, `w → ⟨r, σ⟩`. A word can have several ranked splits. Each split then goes through five gates:

| Gate | Question | Score |
| --- | --- | --- |
| G1 | Does the root form other native Tamil words? | 0, 0.5, 1 |
| G2 | Is the bare root found in other Dravidian languages (Tier A)? Is the suffix native Tamil (Tier B)? | 0.65 tA + 0.35 tB |
| G3 | Is the earliest sense concrete (body, home, nature)? | 0, 0.5, 1 |
| G4 | Does it follow Tamil sound patterns, and is it attested early? | 0 – 1 |
| G5 | How does it relate to any Sanskrit or Pali look-alike? | 0 – 1 by class |

Confidence (0–5) = 1.30 s2 + 1.15 s1 + 0.95 s4 + 0.85 s3 + 0.75 s5

The gate results decide the tag and the review queue. The score is a confidence figure shown beside it. See [docs/DECISIONS.md](docs/DECISIONS.md) for every rule the theory brief left open and how v0.1 resolves it.

## Benchmarks

| Word | Tag | Confidence | Queue |
| --- | --- | --- | --- |
| கடல் *kaṭal* | Pure native | 5.00 | – |
| நீர் *nīr* | Substrate-convergent native | 4.89 | A |
| பொக்கணி *pokkaṇi* | Convergent native | 4.70 | A |
| பூசைகள் *pūcaikaḷ* | Substrate-convergent native | 4.65 | A |
| பொக்குவாய் *pokkuvāy* | Pure native, later compound | 4.53 | – |
| சமுத்திரம் *camuttiram* | Indo-Aryan loan | 1.33 | – |

The evidence behind these six words is taken from the theory brief and has not yet been checked against DEDR or the Madras Tamil Lexicon.

## Quick start

```bash
cd engine
pip install -e ".[dev]"
pytest                                            # run the tests
verchol origin எலிப்பாஷாணம் காலத்தில்              # which source says so
verchol queue --top 30                            # roots that settle the most unclear words
verchol review <id> tamil --reason "…" --reviewer <name>
verchol evaluate ../data/seed/benchmarks.jsonl    # score the benchmark words with the five gates
verchol ingest ../data/seed/benchmarks.jsonl --db verchol.db
verchol export-cypher --db verchol.db > graph.cypher
VERCHOL_DB=verchol.db uvicorn verchol.api:app --reload   # while changing the code; API at /docs
```

Add `--literal` to any command to apply tie-breaker TB-01 exactly as the brief states it. See D-01.

## Review page

The front page is a notepad that marks loanwords (**Notepad**, below). The settings button at the top right opens the pages for review: **Unclear roots**, **Grantha letters** and **Disagreements**.

The review pages list the unclear roots, most used first, with what the dictionaries say. A button also asks the Tamil Etymological Dictionary (sorkuvai.tn.gov.in), which is shown but never decides ([D-19](docs/DECISIONS.md)). One click, or keys 1 to 4, settles a root and every word that waits for it. They also list words with a Grantha letter that the sources call Tamil, and where the two dictionaries disagree.

```bash
verchol serve             # then open http://127.0.0.1:8000; the first answer takes up to 20 seconds
```

Decisions are appended to `data/reviews/origin.jsonl`. Commit that file to keep them. Answers from the Etymological Dictionary are kept in `data/sorkuvai/`.

[foma](https://fomafst.github.io) is optional (`apt install foma`, `brew install foma`). With it, ThamizhiMorph also reads some pronouns and irregular verbs that the engine's own rules miss.

**Notepad** is an empty page with a title, to type or paste on. It marks words as you write: foreign ones in red, hybrids in yellow, a red and green dashed line where the sources disagree (contested), an underline where the origin depends on the meaning, dots where it is unclear. Click one to see its meaning, where it comes from and which source says so. For a word from Sanskrit the box also shows what Sorkuvai says, the Tamil Etymological Dictionary at sorkuvai.tn.gov.in, which follows Devaneya Pavanar ([D-27](docs/DECISIONS.md)). If it has the word from Tamil, it is contested, and the box shows both sides, each with its derivation and sources ([D-29](docs/DECISIONS.md)). A link opens a page on the word in a new tab, with every source quoted in full ([D-32](docs/DECISIONS.md)). Below stands the share of each kind of word, where a word counts as often as it is used.

A word that no source settles and that begins with ட, ர, ல, ய (not யா) or வோ counts as foreign, because no Tamil word begins so. A Sanskrit prefix such as உப is only shown as a hint.

### On Netlify

`netlify.toml` puts the review page online. Netlify does not run Python for visitors, so `scripts/build_site.py` writes every result as plain files, and one small function keeps the decisions.

1. In Netlify, choose "Add new project", then "Import an existing project", and pick this repository. Leave the build settings as they are.
2. Add an environment variable `VERCHOL_PASSPHRASE` with a long passphrase of your own. Without it the page works but saves nothing.
3. Deploy. The page asks for the passphrase beside your name.

Anyone with the address can read the page; only the passphrase saves decisions. A decision takes its word off the list at once, and the words that wait for it follow at the next deploy ("Trigger deploy" in Netlify). To copy the decisions into the repository:

```bash
VERCHOL_PASSPHRASE='...' python scripts/pull_reviews.py https://<your-site>.netlify.app
```

The extension still needs `verchol serve`.

## Review workflow of the five gates

Words in Queue A go through a five-step checklist, enforced in order by the API:

1. Inspect the root cluster
2. Verify the root in other Dravidian branches
3. Separate the senses
4. Audit the Sanskrit or Pali link
5. Set the tag, or lock the word as contested

If two reviewers give different tags, the word is locked as `CONTESTED_ORIGIN` and the engine can't undo the lock. Reviewers can override a gate value, but only to one of the discrete values and only with a reason. Every override is logged.

## Layout

```
engine/
  verchol/      origin (Tamil, foreign or hybrid), mtl, dedr, wiktionary, sorkuvai (dictionaries),
                endings, morph (remove endings), reviews, page/ (review page),
                models, gates, classify (rules), store (SQLite graph), api, cli, cypher export
  cypher/       Neo4j/Memgraph schema and queue query templates
  tests/        benchmarks TC-01–06, edge cases EC-G5-01–05, tie-breakers, store and API
data/seed/      benchmarks.jsonl, the six benchmark words with cited evidence
data/           dedr, mtl, wiktionary, thamizhi-morph: extracted dictionaries and morphology models
scripts/        fetch and extract the dictionaries
docs/           PLAN.md, DECISIONS.md
extension/      Chrome extension (Manifest V3)
```

## Roadmap

See [docs/PLAN.md](docs/PLAN.md). Next: measure against a test set.

## License

MIT. See [LICENSE](LICENSE).

The font Korkai in `engine/verchol/page/fonts/` is by the Roja Muthiah Research Library and the Onemai Foundation, under the [SIL Open Font License](engine/verchol/page/fonts/OFL.txt).
