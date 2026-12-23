"""Root + suffix candidates for a word, ranked for a reviewer.

Draft, paused until the pipeline plan is reviewed: nothing in the engine uses it yet.

Nothing here decides an etymology. Each candidate says where it comes from:

- ``printed``: the Lexicon gives this origin (a foreign one is listed as such);
- ``pattern``: the word differs from a listed root the way other Lexicon words
  differ from theirs. Patterns are learned from the Lexicon's own word-root
  pairs, never written by hand;
- ``compound``: the word splits into two listed words, with a sandhi letter or none;
- ``bare``: the word itself, if a dictionary lists it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from .dedr import DedrLexicon
from .morph import ThamizhiMorph
from .mtl import MtlLexicon, word_key
from .translit import translit

MIN_PAIRS = 3  # a pattern needs this many Lexicon pairs
MIN_STEM = 2  # letters (transliterated) a word must share with its root
MAX_ENDING = 6
GLIDES = ("", "y", "v")
VOWELS = "aāiīuūeēoō"


@dataclass(frozen=True)
class Candidate:
    kind: str
    lemma: str
    root: str  # Tamil script where the Lexicon lists it, else DEDR's transliteration
    suffix: str = ""  # transliterated: "-al", "+ vāy"
    score: float = 0.0  # share of the pattern's possible uses that the Lexicon confirms
    sources: tuple[str, ...] = ()


def _split(word: str, root: str) -> tuple[int, str, str]:
    """Shared letters, then what the root ends in and what the word has instead."""
    n = 0
    while n < min(len(word), len(root)) and word[n] == root[n]:
        n += 1
    return n, root[n:], word[n:]


class CandidateGenerator:
    def __init__(self, mtl: MtlLexicon, dedr: DedrLexicon | None = None,
                 morph: ThamizhiMorph | None = None):
        self.mtl, self.dedr, self.morph = mtl, dedr, morph
        self.script: dict[str, str] = {}
        for k in mtl.by_word:
            self.script.setdefault(translit(k), k)
        self.roots = set(self.script) | (set(dedr.by_tamil) if dedr else set())
        self.roots = {r for r in self.roots if len(r) >= 2}
        self._learn(self._pairs())

    def _pairs(self) -> list[tuple[str, str]]:
        """(word, root) where the Lexicon derives one simple word from another."""
        pairs = {
            (translit(word_key(r["headword"])), translit(word_key(r["origin"][0]["form"])))
            for records in self.mtl.by_word.values()
            for r in records
            if len(r.get("origin", ())) == 1
            and not r.get("compound")
            and r["certainty"] in ("certain", "probable")
            and r["origin"][0].get("language") == "Tamil"
            and "form" in r["origin"][0]
            and not r["origin"][0].get("id_suspect")
        }
        return sorted(p for p in pairs if p[0] != p[1] and all(p))

    def _learn(self, pairs: Iterable[tuple[str, str]]) -> None:
        self.pattern_words: dict[tuple[str, str], list[str]] = defaultdict(list)
        for word, root in pairs:
            n, old, new = _split(word, root)
            if n >= MIN_STEM and len(new) <= MAX_ENDING:
                self.pattern_words[old, new].append(word)
        self.by_ending: dict[str, list[str]] = defaultdict(list)
        for (old, new), words in self.pattern_words.items():
            if len(words) >= MIN_PAIRS:
                self.by_ending[new].append(old)
        # How often a pattern could apply, against how often the Lexicon says it does.
        derived = {w for words in self.pattern_words.values() for w in words}
        possible = Counter(p for w in derived for _, p in self._apply(w))
        self.score = {p: len(self.pattern_words[p]) / (n + 5) for p, n in possible.items()}

    def _apply(self, word: str) -> Iterator[tuple[str, tuple[str, str]]]:
        for n in range(min(MAX_ENDING, len(word) - MIN_STEM) + 1):
            stem, new = word[: len(word) - n], word[len(word) - n :]
            for old in self.by_ending.get(new, ()):
                root = stem + old
                if root != word and root in self.roots:
                    yield root, (old, new)

    def _sources(self, root: str) -> tuple[str, ...]:
        out = [f"MTL {r['headword']}" for r in self.mtl.by_word.get(self.script.get(root, ""), ())]
        out += [f"DEDR {n}" for n in (self.dedr.by_tamil.get(root, ()) if self.dedr else ())]
        return tuple(out)

    def lemmas(self, word: str) -> list[str]:
        """The word itself if listed, then what is left once inflections are stripped."""
        found = [word] if self.mtl.find(word) else []
        if self.morph:
            found += [a.lemma for a in self.morph.analyse(word)]
        return list(dict.fromkeys(found)) or [word]

    def generate(self, word: str, limit: int = 8) -> list[Candidate]:
        """Per lemma at most ``limit``: printed origins, then patterns, compounds and the bare word."""
        return [c for lemma in self.lemmas(word) for c in self._for_lemma(lemma, limit)]

    def _for_lemma(self, lemma: str, limit: int) -> list[Candidate]:
        printed = []
        for r in self.mtl.find(lemma):
            for o in [r, *r.get("also", ())]:
                members = [m for m in o.get("origin", ()) if "form" in m]
                if members:
                    name = " + ".join(m["form"] for m in members)
                    if members[0]["language"] != "Tamil":
                        name = f"{members[0]['language']} {name}"
                    printed.append(Candidate("printed", lemma, name,
                                             sources=(f"MTL {r['headword']}: {o['certainty']}",)))
        w = translit(word_key(lemma))
        best: dict[str, tuple[str, str]] = {}
        for root, p in self._apply(w):
            if root not in best or self.score.get(p, 0) > self.score.get(best[root], 0):
                best[root] = p
        patterns = []
        for root, p in best.items():
            words = self.pattern_words[p]
            like = ", ".join(self.script[x] for x in words if x != w and x in self.script and x != root)
            like = ", ".join(like.split(", ")[:3])
            patterns.append(Candidate(
                "pattern", lemma, self.script.get(root, root), (f"-{p[0]} > " if p[0] else "") + f"-{p[1]}",
                round(self.score.get(p, 0), 3),
                (f"{len(words)} Lexicon pairs, as in {like}", *self._sources(root))))
        patterns.sort(key=lambda c: (-c.score, -len(c.root), c.root))
        rest = self._compounds(lemma, w)
        if bare := self._sources(w):
            rest.append(Candidate("bare", lemma, lemma, sources=bare))
        return [*dict.fromkeys(printed), *patterns[:limit], *rest[:limit]]

    def _compounds(self, lemma: str, w: str) -> list[Candidate]:
        out = []
        for i in range(3, len(w) - 2):
            for cut in {i, *(i + len(g) for g in GLIDES if g and w.startswith(g, i)),
                        *((i + 1,) if w[i] in "kctpṅñnm" and w[i : i + 1] == w[i + 1 : i + 2] else ())}:
                a, b = w[:i], w[cut:]
                if cut > i and w[i] in "yv" and a[-1] not in VOWELS:
                    continue  # a glide only stands after a vowel
                if len(b) >= 3 and a in self.script and b in self.script:
                    out.append(Candidate("compound", lemma, self.script[a], f"+ {b}",
                                         sources=(*self._sources(a), *self._sources(b))))
        # Longer second members first: short ones match by accident.
        return sorted(out, key=lambda c: (-min(len(translit(c.root)), len(c.suffix) - 2), c.root))
