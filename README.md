# Verchol (வேர்ச்சொல்)

*"Root word"*

Verchol is an etymological engine for Tamil. For each word, it works out the root and suffixes, scores the evidence that the word is native Dravidian or borrowed from Sanskrit or Pali, and sends uncertain words to a human reviewer. Every score can be traced back to a cited source.

It has two parts:

- **`engine/`**: the scoring engine, a property-graph store and a review API (Python). Status: v0.1.
- **`extension/`**: a Chrome extension that highlights loanwords in Tamil web pages, using the lexicon the engine builds. Status: not started.

## How it decides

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
pytest                                            # 28 tests
verchol evaluate ../data/seed/benchmarks.jsonl    # score the benchmark words
verchol ingest ../data/seed/benchmarks.jsonl --db verchol.db
verchol export-cypher --db verchol.db > graph.cypher
VERCHOL_DB=verchol.db uvicorn verchol.api:app --reload   # review API at /docs
```

Add `--literal` to any command to apply tie-breaker TB-01 exactly as the brief states it. See D-01.

## Review workflow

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
  verchol/      models, gates, classify (rules), store (SQLite graph), api, cli, cypher export
  cypher/       Neo4j/Memgraph schema and queue query templates
  tests/        benchmarks TC-01–06, edge cases EC-G5-01–05, tie-breakers, store and API
data/seed/      benchmarks.jsonl, the six benchmark words with cited evidence
docs/           DECISIONS.md
extension/      Chrome extension (not started)
```

## Roadmap

- Extract DEDR and Madras Tamil Lexicon entries into `data/` and replace the brief's claims with cited entries
- Generate root and suffix candidates: ThamizhiMorph for inflections, plus rules for derivational suffixes
- Add a Sangam corpus lookup for Gate 4
- Build a minimal review UI on top of the API
- Build the extension, reading tags from the engine's lexicon

## License

MIT. See [LICENSE](LICENSE).
