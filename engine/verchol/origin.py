"""Is a word Tamil, foreign or hybrid, and which source says so? (DECISIONS.md D-16, D-17, D-20, D-21)

Runs beside the five gates and changes nothing in them. For each Lexicon entry,
the first source that answers decides:

0. the owner's review;
1. DEDR, matched by spelling *and* meaning;
2. the Lexicon's printed origin, followed back to the last root, part by part;
3. the Lexicon's asterisk on words of non-Tamil origin (pages 1-506);
4. Wiktionary, matched by spelling and meaning;
5. a Grantha letter: foreign, language not claimed.

What no source settles is ``UNCLEAR`` and names what it waits for, so that one
review of a root settles every word built on it.
"""

from __future__ import annotations

import json
import re
import shutil
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path
from typing import Any

from .dedr import DedrLexicon, dedr_key
from .endings import strip
from .morph import ThamizhiMorph
from .mtl import MtlLexicon
from .translit import translit
from .wiktionary import SOURCE as WIKTIONARY
from .wiktionary import Wiktionary
from .sorkuvai import SOURCE as SCHOOL
from .sorkuvai import Entry, EtymologicalDictionary, page, start, view, whole
from .wiktionary import origin as wiktionary_origin

LEXICON = "Madras Tamil Lexicon"
REVIEW = "Owner's review"
LAST_STARRED_PAGE = 506  # Lexicon, plan of the work, I.3


class Label(str, Enum):
    TAMIL = "tamil"
    DRAVIDIAN = "other_dravidian"  # from Telugu, Kannada..., alone or beside Tamil
    FOREIGN = "foreign"
    HYBRID = "hybrid"  # a foreign part and a Tamil (or Dravidian) one
    FOREIGN_OR_HYBRID = "foreign_or_hybrid"  # only the asterisk says so
    CONTESTED = "contested"  # a loan that Pavanar's school has from Tamil (D-29); compounds do not use it
    BY_MEANING = "by_meaning"  # of a spelling only: its meanings have different origins
    UNCLEAR = "unclear"


DRAVIDIAN_LANGUAGES = {"Telugu", "Kannada", "Old Kannada", "Malayalam", "Tulu", "Kurukh", "Coorgee", "Gondi"}
GRANTHA = re.compile("[ஜஶஷஸஹ]|க்ஷ")
# No Tamil word begins with these (D-25); யா- is allowed.
FIRST = re.compile("[டரல]|ய(?![ாிீெேைொ்])|வோ")
SOUND = re.compile("ென(?:ல்|்று|்ற|வே)?$")  # imitates a sound: டமாரெனல்
SIGN = "[\u0bbe-\u0bcd\u0bd7]"
# At least 98% of the settled words with these are foreign or hybrid (D-25). A hint for the owner, not a rule.
PREFIXES = tuple("உப அபி பிரதி நிர் நிஷ் துஷ் அப சக சத் மகா ஏக தேவ யோ வியா லோ".split())
TWO_ORIGINS = "DEDR lists a later meaning, the Lexicon calls the main one a loan"
GRANTHA_TAMIL = "It has a Grantha letter, but the sources lead to Tamil or Dravidian words"
NAMES_OTHERS = re.compile("Sanskrit|Pali|Prakrit|Hindi|Urdu|Marathi|Persian|Arabic|Portuguese|Dutch|French|English|Telugu|Kannada")
SETTLED = {Label.TAMIL, Label.DRAVIDIAN, Label.FOREIGN, Label.HYBRID}


@dataclass(frozen=True)
class Evidence:
    source: str  # "DEDR", LEXICON, WIKTIONARY, "Spelling", "Owner's review"
    entry: str  # "4885", "மீன்²"
    says: str
    url: str = ""


@dataclass(frozen=True)
class Part:
    form: str
    label: Label
    language: str = ""
    gloss: str = ""  # in a few words, where it is clear which entry the part is


@dataclass(frozen=True)
class Decision:
    label: Label
    evidence: tuple[Evidence, ...] = ()
    language: str = ""  # of the foreign part, when a source names it
    parts: tuple[Part, ...] = ()
    waits_for: frozenset[str] = frozenset()  # entry ids, "part:<form>" or "which:<form>"
    check: str = ""  # settled, but worth the owner's eye


@dataclass(frozen=True)
class Sense:
    """One dictionary word behind a spelling."""

    id: str
    headword: str
    gloss: str
    decision: Decision
    also: tuple[Evidence, ...] = ()  # what other sources say that did not decide; of a contested one, those for Tamil
    other: tuple[Evidence, ...] = ()  # of a contested one, those that take no side
    more: str = ""  # its later meanings
    usual: str = ""  # the one of them that people usually mean, confirmed by the owner (D-35)


@dataclass(frozen=True)
class WordResult:
    word: str
    label: Label
    senses: tuple[Sense, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Question:
    """One thing the owner can settle, with what the dictionaries print about it."""

    id: str
    form: str
    words: int  # unclear words that wait for it
    waiting: tuple[Sense, ...]  # the first 50 of them
    lexicon: tuple[Sense, ...]
    dedr: tuple[Evidence, ...]
    wiktionary: tuple[Evidence, ...] = ()
    hint: str = ""  # what the beginning of the word suggests


@dataclass
class _Entry:
    id: str
    r: dict[str, Any]
    stem: str
    number: str
    verb: bool
    page: int
    meaning: frozenset[str] = field(default_factory=frozenset)  # of every sense
    first: frozenset[str] = field(default_factory=frozenset)  # of the first


# --- spelling ---------------------------------------------------------------

_NUMBER = "¹²³⁴⁵⁶⁷⁸⁹⁰"


def _head(form: str) -> tuple[str, str, bool]:
    """Stem, homonym number, and whether it is a verb: "கட-த்தல்", "பூ²-", "செம்-மை"."""
    form = re.sub(r"\([^)]*\)|\[[^\]]*\]|\s", "", form)
    number = "".join(c for c in form if c in _NUMBER)
    stem, hyphen, ending = re.sub(f"[{_NUMBER}]", "", form).partition("-")
    if ending == "மை":
        return stem + ending, number, False
    return stem, number, bool(hyphen)


def bare_stem(form: str) -> str:
    """The word without homonym number and dictionary ending."""
    return _head(form)[0]


def _roman(text: str) -> str:
    return re.sub(r"[^\w\u0300-\u036f]", "", unicodedata.normalize("NFC", text))


CONSONANT = re.compile(r"[^aāiīuūeēoōAĀIĪUŪEĒOŌ]")
# Final letter before another word -> what it may stand for (reverse புணர்ச்சி).
_FINALS = {"ṟ": "lṉ", "ṭ": "ḷṇ", "ṇ": "ḷ", "ṉ": "l", "ṅ": "m", "ñ": "m", "n": "m", "m": "ṉ"}
_INITIALS = {"ṭ": "t", "ṟ": "t", "ṇ": "n", "ṉ": "n", "ñ": "n"}


def _as_first(s: str) -> list[str]:
    """Dictionary spellings a non-final part may stand for."""
    out = [s, s + "m", s + "u", s + "mai"]
    out += [s[:-1] + x for x in _FINALS.get(s[-1:], "")]
    if len(s) > 3 and s[-1] == "u" and s[-2] == s[-3] and s[-2] in "ṭṟ":
        out.append(s[:-2] + "u")  # vīṭṭu -> vīṭu
    if len(s) > 3 and s[-1] == s[-2] and s[-1] in "ṭṟ":
        out.append(s[:-1] + "u")  # vīṭṭ(-il) -> vīṭu
    return out


def _as_last(s: str) -> list[str]:
    return [s] + ([_INITIALS[s[0]] + s[1:]] if s[:1] in _INITIALS else [])


# --- meaning ----------------------------------------------------------------

_GENERIC = set(
    "the and with for from which that used its his her their who kind sort sp esp etc see also having being "
    "made make become cause get give put take one any all not very other certain various like such person "
    "thing things small large big great name term part state act use used way form especially applied fig "
    "tree plant species variety common loc coll prob into upon than when where without are was has have "
    "man people place id intr tr adj adv pple imper pron said denoting expr signifying".split()
)


def _meaning(*texts: str) -> frozenset[str]:
    out = set()
    for w in re.findall(r"[a-z]{3,}", " ".join(texts).lower()):
        if w in _GENERIC:
            continue
        w = re.sub(r"(?<=[a-z]{3})(?:ness|ing|ed|es|s|ly)$", "", w)
        out.add(re.sub(r"(.)\1$", r"\1", w).rstrip("e"))
    return frozenset(out)


def _same_as(f: dict[str, Any], forms: list[dict[str, Any]]) -> str:
    """The meaning of the form that DEDR points to: "uruvam = uru n." (D-36)."""
    m = re.fullmatch(r"= (\S+)(?: \w+)?", f.get("gloss", ""))
    return next((x.get("gloss", "") for x in forms if m and (x["language"], x["form"]) == (f["language"], m[1])), "")


# --- the engine -------------------------------------------------------------


class OriginEngine:
    def __init__(self, mtl: MtlLexicon, dedr: DedrLexicon, morph: ThamizhiMorph | None = None,
                 reviews: Iterable[dict[str, Any]] = (), wiktionary: Wiktionary | None = None,
                 school: EtymologicalDictionary | None = None, usual: Iterable[dict[str, Any]] = ()):
        self.school = dict(school.all()) if school else {}
        self.dedr, self.morph, self.wiktionary = dedr, morph, wiktionary or Wiktionary([])
        self.entries: list[_Entry] = []
        self.by_id: dict[str, int] = {}
        self.by_stem: dict[str, list[int]] = defaultdict(list)
        self.by_roman: dict[str, list[int]] = defaultdict(list)
        for r in mtl.records:
            stem, number, verb = _head(r["headword"])
            page = int(r.get("url", "").rpartition("=")[2] or 0)
            key = f"mtl:{page}:{r['headword']}"
            n = 2
            while key in self.by_id:  # printed twice on a page
                key = f"mtl:{page}:{r['headword']}#{n}"
                n += 1
            i = len(self.entries)
            self.entries.append(_Entry(key, r, stem, number, verb, page,
                                       _meaning(r.get("gloss", ""), r.get("more", "")),
                                       _meaning(r.get("gloss", ""))))
            self.by_id[key] = i
            if re.match(r"(?:The )?[Cc]ompound of$", r.get("gloss", "")):
                continue  # the name of a letter, not a word
            self.by_stem[stem].append(i)
            for roman in {_roman(r.get("translit", "")), translit(stem)}:
                if roman:
                    self.by_roman[roman].append(i)
        # spelling -> the entry people usually mean by it, once the owner has confirmed it (D-31)
        usual = [u for u in usual if u.get("confirmed") and u["is"] in self.by_id]
        self.usual = {u["word"]: self.by_id[u["is"]] for u in usual}
        self.usual_sense = {u["is"]: u["sense"] for u in usual if "sense" in u}
        self.kinds = {(translit(e.stem), self._kind(e)) for e in self.entries}
        self.by_printed: dict[tuple[str, str], list[int]] = defaultdict(list)  # loan form -> words the Lexicon has from it
        for i, e in enumerate(self.entries):
            if not e.verb and not e.r.get("compound") and len(origin := e.r.get("origin", ())) == 1 and "form" in origin[0]:
                self.by_printed[origin[0].get("language", ""), origin[0]["form"]].append(i)
        self.dedr_meaning: dict[str, list[tuple[str, dict[str, Any], frozenset[str]]]] = defaultdict(list)
        for n, e in dedr.entries.items():
            tamil = [f for f in e["forms"] if f["language"] == "Tamil" and not f.get("doubtful")]
            group = _meaning(*(f.get("gloss", "") for f in tamil)) or _meaning(*(f.get("gloss", "") for f in e["forms"]))
            for f in tamil:
                own = _meaning(_same_as(f, e["forms"]) or f.get("gloss", ""))
                self.dedr_meaning[dedr_key(f["form"])].append((n, f, own or group))
        self.reviews: dict[str, dict[str, Any]] = {}
        self._done: dict[int, Decision] = {}
        self._draft: dict[int, Decision] = {}  # of a circle being settled
        self._asked: set[int] | None = None  # entries needed by the one being tried
        self._waits: dict[str, list[int]] | None = None
        self._prefixes: dict[str, list[int]] | None = None
        self._used_by: dict[str | int, set[int]] = defaultdict(set)  # what to redo after a review
        for review in reviews:
            self.review(review)

    @classmethod
    def load(cls, dedr: str | Path, mtl: str | Path, morph: str | Path | None = None,
             reviews: Iterable[dict[str, Any]] = (), wiktionary: str | Path | None = None,
             school: str | Path | None = None, usual: str | Path | None = None) -> OriginEngine:
        """``morph`` is used only where foma is installed."""
        use_morph = morph and shutil.which("flookup")
        return cls(MtlLexicon.load(mtl), DedrLexicon.load(dedr), ThamizhiMorph(morph) if use_morph else None, reviews,
                   Wiktionary.load(wiktionary) if wiktionary else None,
                   EtymologicalDictionary(school) if school else None,
                   map(json.loads, Path(usual).read_text(encoding="utf-8").splitlines())
                   if usual and Path(usual).exists() else ())

    @staticmethod
    def _kind(e: _Entry) -> str:
        if not e.verb:
            return "noun"
        return "strong" if re.search("த்த(?:ல்|\\[)", e.r["headword"]) else "weak"

    # ---------- public ----------

    def review(self, review: dict[str, Any]) -> None:
        """Take in one owner's decision. The last one on an id counts; ``unclear`` withdraws it."""
        if Label(review["label"]) == Label.UNCLEAR:
            self.reviews.pop(review["id"], None)
        else:
            self.reviews[review["id"]] = review
        self._waits = self._prefixes = None
        stale: list[str | int] = [self.by_id.get(review["id"], review["id"])]
        while stale:
            key = stale.pop()
            self._done.pop(key, None)
            stale += self._used_by.pop(key, ())

    def _reviewed(self, key: str, name: str) -> Decision | None:
        if not (r := self.reviews.get(key)):
            return None
        says = f"{r['reason']} ({r['reviewer']}, {r['date']})"
        return Decision(Label(r["label"]), (Evidence(REVIEW, name, says),), r.get("language", ""))

    def known(self, key: str) -> bool:
        """Whether a review of this id can have an effect."""
        kind, _, rest = key.partition(":")
        return key in self.by_id if kind == "mtl" else kind in ("part", "which", "word") and bool(rest)

    def decide(self, word: str) -> WordResult:
        """Every dictionary word behind a spelling, inflected or not, and one label for them all (``_overall``)."""
        found = list(self.by_stem.get(word, ()))
        if self.morph:
            for a in self.morph.analyse(word):
                verb = a.features.startswith("verb")
                hits = [i for i in self.by_stem.get(a.lemma, ()) if self.entries[i].verb == verb]
                found += [i for i in hits if i not in found]
        note = ""
        usual = self.usual.get(word)
        if not found:
            for stem, verb in strip(translit(word), lambda s, kind: (s, kind) in self.kinds):
                new = [i for i in self.by_roman[stem] if self.entries[i].verb == verb and i not in found
                       and translit(self.entries[i].stem) == stem]
                found += new
                if new and not verb and usual is None:
                    usual = self.usual.get(self.entries[new[0]].stem)
            if found:
                note = "ending removed"
        if found:
            found = sorted(found)
            if usual is not None:
                senses = [s for i in (usual, *(i for i in found if i != usual)) for s in self._meanings(i)]
                return self._overall(word, senses, note, usual=True)
            main = self._main(found)
            before = [s for i in found[:main] for s in self._meanings(i)]
            return self._overall(word, before + [s for i in found[main:] for s in self._meanings(i)], note, len(before))
        return self._unlisted(word)

    @staticmethod
    def _overall(word: str, senses: list[Sense], note: str = "", main: int = 0,
                 usual: bool = False) -> WordResult:
        """One label for a spelling with several meanings (D-21). A ``usual`` main meaning decides alone (D-31).

        Settled meanings decide, unless the main one is not among them: a rarer meaning
        must not speak for it.
        """
        unclear = [s for s in senses if s.decision.label == Label.UNCLEAR]
        labels = {s.decision.label for s in senses} - {Label.UNCLEAR}
        if len(labels) > 1 and labels - {Label.FOREIGN_OR_HYBRID} in ({Label.FOREIGN}, {Label.HYBRID}):
            labels = {Label.FOREIGN_OR_HYBRID}
        notes = [note] if note else []
        if senses[main].decision.label == Label.CONTESTED or usual and senses[main] not in unclear:
            label = senses[main].decision.label
            if len(labels) > 1 or unclear:
                notes.append("other meanings may have another origin")
        elif len(labels) > 1:
            label = Label.BY_MEANING
        elif labels and senses[main] not in unclear:
            label = labels.pop()
            if unclear:
                notes.append(f"{len(unclear)} other meaning{'s are' if unclear[1:] else ' is'} unclear")
        else:
            label = Label.UNCLEAR
            if labels:
                notes.append("the main meaning is unclear")
        return WordResult(word, label, tuple(senses), "; ".join(notes))

    def decide_all(self, words: list[str]) -> list[WordResult]:
        """Many words at once, for a whole page."""
        if not self.morph:
            return [self.decide(w) for w in words]
        self.morph.prepare(words)
        try:
            return [self.decide(w) for w in words]
        finally:
            self.morph.forget()

    def decide_entry(self, entry_id: str) -> Decision:
        return self._decide(self.by_id[entry_id])

    def all(self) -> Iterable[Sense]:
        return (self._sense(i) for i in range(len(self.entries)))

    def queue(self) -> list[tuple[str, int, tuple[str, ...]]]:
        """What unclear words wait for: (id, how many words, examples), most used first."""
        return [(k, len(v), tuple([self.entries[i].r["headword"] for i in v if self.entries[i].id != k][:5]))
                for k, v in sorted(self._waiting().items(), key=lambda x: (-len(x[1]), x[0]))]

    def _waiting(self) -> dict[str, list[int]]:
        """Queue id -> the entries that wait for it. Kept until the next review."""
        if self._waits is None:
            self._waits = defaultdict(list)
            for i in range(len(self.entries)):
                for key in self._decide(i).waits_for:
                    self._waits[key].append(i)
        return self._waits

    def words(self) -> list[str]:
        """Every spelling the Lexicon lists, and those only Wiktionary settles."""
        return sorted(set(self.by_stem) | set(self.wiktionary.settling.values()))

    def grantha(self) -> list[tuple[str, int, tuple[str, ...]]]:
        """The part of the queue with a Grantha letter that the sources call Tamil (D-22)."""
        return [x for x in self.queue() if x[0] in self.by_id and self.decide_entry(x[0]).check == GRANTHA_TAMIL]

    def question(self, key: str) -> Question:
        """Everything needed to answer one item of the queue."""
        if not self.known(key):
            raise KeyError(key)
        kind, _, form = key.partition(":")
        if kind == "mtl":
            e = self.entries[self.by_id[key]]
            form, roman, found = e.r["headword"], translit(e.stem), [self.by_id[key]]
        elif kind == "part":
            roman = form
            found = self._part(form)
            form = self.entries[found[0]].stem if found else form
        else:
            roman, found = translit(_head(form)[0]), self._targets(form)
        waiting = [i for i in self._waiting().get(key, ()) if self.entries[i].id != key]
        words = {self.entries[i].stem for i in found} or {_head(form)[0]}
        return Question(
            key, form, len(waiting), tuple(self._sense(i) for i in waiting[:50]), tuple(self._sense(i) for i in found),
            tuple(self._cite_dedr(n, f) for n, f, _ in self.dedr_meaning.get(dedr_key(roman), [])),
            tuple(self._cite_wiktionary(r, gloss=True) for w in sorted(words)
                  for r in self.wiktionary.by_word.get(w, ()) if r.get("etymology")),
            self._hint(self.entries[found[0]].stem) if kind == "mtl" else "")

    def _hint(self, stem: str) -> str:
        """How the other words with the same Sanskrit prefix turned out (D-25)."""
        prefix = next((p for p in PREFIXES if self._begins(stem, p)), None)
        if not prefix:
            return ""
        if self._prefixes is None:
            self._prefixes = {p: [0, 0] for p in PREFIXES}
            for i, e in enumerate(self.entries):
                for p in PREFIXES:
                    if self._begins(e.stem, p) and (label := self._decide(i).label) != Label.UNCLEAR:
                        self._prefixes[p][label in (Label.TAMIL, Label.DRAVIDIAN)] += 1
        loans, native = self._prefixes[prefix]
        return f"Other words that begin with {prefix}: {loans} foreign or hybrid, {native} Tamil or Dravidian"

    @staticmethod
    def _begins(stem: str, prefix: str) -> bool:
        """In whole letters: உப does not begin உப்பு."""
        return stem.startswith(prefix) and len(stem) > len(prefix) and not re.match(SIGN, stem[len(prefix):])

    def unsettled(self) -> int:
        return sum(self._decide(i).label not in SETTLED for i in range(len(self.entries)))

    def name(self, key: str) -> tuple[str, str]:
        """Form and meaning of a queue item, for lists."""
        if key in self.by_id:
            e = self.entries[self.by_id[key]]
            return e.r["headword"], e.r.get("gloss", "")
        kind, _, form = key.partition(":")
        found = self._part(form) if kind == "part" else []
        return self.entries[found[0]].stem if found else form, ""

    def _part(self, roman: str) -> list[int]:
        return next((f for s in (*_as_last(roman), *_as_first(roman)) if (f := self._lookup(s))), [])

    def checks(self) -> list[Sense]:
        """Settled, but the two dictionaries may disagree."""
        return [s for s in self.all() if s.decision.check]

    # ---------- one entry ----------

    def _dedr_gloss(self, n: str, f: dict[str, Any]) -> str:
        """A meaning as printed. If it is "id." (the same) or missing, with that of the last form that
        has one, else of the next (D-30)."""
        gloss, forms = f.get("gloss", ""), self.dedr.entries[n]["forms"]
        if same := _same_as(f, forms):
            return f"{gloss}. ({same})"
        if not re.fullmatch(r"(?:id\.?)?", gloss):
            return gloss
        at = next((k for k, x in enumerate(forms) if x is f), 0)
        told = next((x for x in (*reversed(forms[:at]), *forms[at:])
                     if not re.match(r"id\b|$", x.get("gloss", ""))), None)
        return f"{gloss and 'id. '}(as {told['language']} {told['form']}: {told['gloss']})" if told else gloss

    def _cite_dedr(self, n: str, f: dict[str, Any]) -> Evidence:
        r = self.dedr.entries[n]
        return Evidence("DEDR", n, f"{f['form']}: {self._dedr_gloss(n, f)}{self._in_print(r)}", r.get("url", ""))

    @staticmethod
    def _in_print(r: dict[str, Any]) -> str:
        """Where to find a group that the online edition leaves out (D-36)."""
        return f" (printed edition, p. {r['page']}; missing online)" if r.get("print_only") else ""

    @staticmethod
    def _cite_wiktionary(r: dict[str, Any], gloss: bool = False) -> Evidence:
        says = r.get("etymology") or "from " + ", ".join(o["language"] for o in r["origin"])
        return Evidence(WIKTIONARY, r["word"], f"{r['gloss']}: {says}" if gloss else says, r["url"])

    def _sense(self, i: int) -> Sense:
        e = self.entries[i]
        d = self._decide(i)
        d, also, other = self._contest(e, d) or (d, self._also(e, d), ())
        return Sense(e.id, e.r["headword"], e.r.get("gloss", "") or f"see {e.r['see']}" if "see" in e.r
                     else e.r.get("gloss", ""), d, also, other, e.r.get("more", ""), self.usual_sense.get(e.id, ""))

    def _also(self, e: _Entry, d: Decision) -> tuple[Evidence, ...]:
        """What Wiktionary says of a loan where it did not decide (D-28). Any shared meaning will do, because
        the text is only shown: the Lexicon has "picture" as a later meaning of படம்¹ "cloth"."""
        if d.label not in (Label.FOREIGN, Label.HYBRID, Label.FOREIGN_OR_HYBRID) or any(
                x.source == WIKTIONARY and x.entry == e.stem for x in d.evidence):
            return ()
        return tuple(dict.fromkeys(self._cite_wiktionary(r, gloss=True) for r in self.wiktionary.by_word.get(e.stem, ())
                                   if r.get("etymology") and (r["pos"] == "verb") == e.verb
                                   and _meaning(r["gloss"]) & e.meaning))

    def learn(self, word: str, entries: list[Entry]) -> None:
        """Take in what the Etymological Dictionary's site has just answered."""
        self.school[word] = entries

    def _contest(self, e: _Entry, d: Decision) -> tuple[Decision, tuple[Evidence, ...], tuple[Evidence, ...]] | None:
        """A loan, or a word that is partly one (D-35), that Pavanar's school derives from Tamil, in the same meaning (D-29): the decision with all
        sources for a loan, the sources for Tamil, and those that take no side."""
        if not (school := self._defended(e, d)):
            return None
        loan, tamil, other = [*d.evidence], [Evidence(
            SCHOOL, x.headword, f"{x.meaning}: {x.origin}", page(x.headword)) for x in school], []
        for r in self.wiktionary.by_word.get(e.stem, ()):
            if (r["pos"] == "verb") != e.verb or not (r.get("etymology") or r.get("origin")) \
                    or not _meaning(r["gloss"], r.get("more", "")) & e.meaning:
                continue
            side = tamil if self._from_tamil(r) else loan if (o := wiktionary_origin(r)) and o[0] == "foreign" else other
            if side is not loan or not any(x.source == WIKTIONARY for x in d.evidence):
                side.append(self._cite_wiktionary(r, gloss=True))
        return (replace(d, label=Label.CONTESTED, evidence=tuple(dict.fromkeys(loan))), tuple(dict.fromkeys(tamil)),
                tuple(dict.fromkeys(other)))

    def _defended(self, e: _Entry, d: Decision, seen: frozenset[str] = frozenset()) -> list[Entry]:
        """The school's entries that call this loan Tamil. "சித்தாந்தம் → சித்தாந்தி" does so only if
        the school also has சித்தாந்தம் from Tamil."""
        if d.label not in (Label.FOREIGN, Label.HYBRID, Label.FOREIGN_OR_HYBRID) or any(x.source == REVIEW for x in d.evidence):
            return []
        meaning = e.meaning
        if "see" in e.r and not meaning:  # மனது has nothing printed but "see மனசு"
            targets = [self.entries[i] for i in self._targets(e.r["see"])]
            if not self.school.get(e.stem):
                # மாரியம்மன், "see மாரி", is not contested because மாரி is: it only has it as a part (D-35)
                return [] if d.label != Label.FOREIGN else [x for t in targets if t.stem not in seen
                        for x in self._defended(t, self._decide(self.by_id[t.id]), seen | {e.stem})]
            meaning = frozenset().union(*(t.meaning for t in targets))
        plain = e.r.get("gloss", "").lower().split(",")[0]  # "plant" is too common a word to be compared otherwise

        def shared(x: Entry) -> str:
            """The meaning they have in common. One that is printed later must share half its words (D-32)."""
            if (m := _meaning(x.meaning)) & e.first or 2 * len(m & meaning) >= len(m) > 0:
                return x.meaning
            return next((t for t in (x.meaning, *x.later) if 2 * len((m := _meaning(t)) & e.first) >= len(m) > 0
                         or plain and t.lower().split(",")[0].strip() == plain), "")

        same = [replace(x, meaning=m) for x in self.school.get(e.stem, ()) if view(x.origin) and (m := shared(x))]
        same = [x for x in same if _meaning(x.meaning) & e.first] or same  # the main meaning, if it is there
        if any(view(x.origin) == "loan" for x in same):
            return []
        if d.label != Label.FOREIGN:  # "திரு + மலை" only names the parts, which are looked up by themselves (D-35)
            same = [x for x in same if whole(x)]
        return [x for x in same if self._stands(start(x.origin), seen | {e.stem})]

    def _stands(self, word: str, seen: frozenset[str]) -> bool:
        """Whether a derivation may start from this word: not from a loan, unless that one is defended too."""
        if word in seen:  # printed under itself: "அதிகாரி → Skt. adhikārin"
            return True
        found = self.by_stem.get(word, ())
        return not found or any(
            (d := self._decide(i)).label not in (Label.FOREIGN, Label.HYBRID, Label.FOREIGN_OR_HYBRID)
            or self._defended(self.entries[i], d, seen) for i in found)

    def _from_tamil(self, r: dict[str, Any]) -> bool:
        """Whether Wiktionary derives a word from Dravidian, or from Tamil words that are no loans themselves:
        அனுபவி from அனுபவம் says nothing about the root."""
        if (o := wiktionary_origin(r)) or r.get("doubtful"):
            return bool(o) and o[0] == "tamil"
        text = r.get("etymology", "")
        words = re.findall("(?<![-\u0b80-\u0bff])[\u0b82-\u0bd7]+", text.partition(".")[0])
        return bool(words) and text.startswith("From ") and not NAMES_OTHERS.search(text) and all(
            {self._decide(i).label for i in self.by_stem.get(w, ())} - {Label.UNCLEAR} == {Label.TAMIL} for w in words)

    def _meanings(self, i: int) -> list[Sense]:
        """An entry whose meanings have two origins is shown as two: மணி "gem" is a loan in the
        Lexicon, "bell" is Dravidian in DEDR. Compounds built on it wait for the owner, whose review
        settles them, not the word itself (D-36)."""
        s = self._sense(i)
        two = self._dedr(self.entries[i])[0]
        if not two or two.check != TWO_ORIGINS:
            return [s]
        lexicon, dedr = two.evidence
        language = self.entries[i].r["origin"][0].get("language", "")
        loan = Decision(Label.FOREIGN, (lexicon,), language)
        return [Sense(s.id, s.headword, s.gloss, *(self._contest(self.entries[i], loan) or (loan, s.also))),
                Sense(s.id, s.headword, dedr.says.partition(": ")[2].partition(" (printed edition")[0], Decision(
                    Label.FOREIGN if self.dedr.entries[dedr.entry].get("appendix") else Label.TAMIL, (dedr,)))]

    def _decide(self, i: int) -> Decision:
        if i not in self._done:
            self._solve(i)
        return self._done[i]

    def _look(self, i: int) -> Decision:
        """What another entry is, as far as known while solving."""
        if self._asked is None:
            return self._decide(i)
        self._asked.add(i)
        return self._done.get(i) or self._draft.get(i) or Decision(
            Label.UNCLEAR, waits_for=frozenset({self.entries[i].id}))

    def _try(self, i: int) -> tuple[Decision, set[int]]:
        """Decide with what is known now, and say which entries were needed."""
        self._asked = set()
        try:
            d = self._work_out(i)
            for j in self._asked:
                self._used_by[j].add(i)
            return d, self._asked
        finally:
            self._asked = None

    def _solve(self, root: int) -> None:
        """Settle the entries it rests on first. Entries that refer to each other in a circle
        are settled together, so the answer never depends on which was asked for first
        (Tarjan's strongly connected components)."""
        order: dict[int, int] = {}
        low: dict[int, int] = {}
        stack: list[int] = []
        walk: list[tuple[int, Iterable[int]]] = []

        def enter(i: int) -> None:
            d, needs = self._try(i)
            if all(j in self._done for j in needs):
                self._done[i] = d
                return
            order[i] = low[i] = len(order)
            stack.append(i)
            walk.append((i, iter(sorted(needs))))

        enter(root)
        while walk:
            i, needs = walk[-1]
            for j in needs:
                if j in self._done:
                    continue
                if j in order:
                    low[i] = min(low[i], order[j])
                    continue
                enter(j)
                if j not in self._done:
                    break
            else:
                walk.pop()
                if walk:
                    low[walk[-1][0]] = min(low[walk[-1][0]], low[i])
                if low[i] == order[i]:
                    group = stack[stack.index(i) :]
                    del stack[-len(group) :]
                    self._settle(group)

    def _settle(self, group: list[int]) -> None:
        if len(group) > 1:
            for _ in range(len(group) + 1):
                new = {i: self._try(i)[0] for i in group}
                same = all(i in self._draft and self._draft[i].label == new[i].label for i in group)
                self._draft = new
                if same:
                    break
            # an unclear member stands for itself, so that a review of it settles the rest
            self._draft = {i: d if d.label != Label.UNCLEAR else Decision(
                d.label, d.evidence, d.language, d.parts, frozenset({self.entries[i].id}))
                for i, d in self._draft.items()}
        final = {i: self._try(i)[0] for i in group}
        self._draft = {}
        self._done.update(final)

    def _cite(self, e: _Entry, says: str) -> Evidence:
        name = e.r["headword"] + (" (supplement)" if e.r.get("supplement") else "")
        return Evidence(LEXICON, name, says, e.r.get("url", ""))

    def _work_out(self, i: int) -> Decision:
        e = self.entries[i]
        reviewed = self._reviewed(e.id, e.r["headword"])
        by_dedr, other_meaning = self._dedr(e)
        if reviewed and by_dedr and by_dedr.check == TWO_ORIGINS:
            # says which of the two the words built on it mean (D-36)
            lexicon, dedr = by_dedr.evidence
            loan = reviewed.label == Label.FOREIGN
            return Decision(reviewed.label, (lexicon if loan else dedr, *reviewed.evidence),
                            reviewed.language or (loan and e.r["origin"][0].get("language", "") or ""))
        if reviewed:
            return reviewed
        if by_dedr:
            return by_dedr
        d = self._printed(e, i) or self._reference(e, i)
        cognates = [c for c in e.r.get("cognates", ()) if c["language"] in DRAVIDIAN_LANGUAGES]
        if d is None and cognates and "origin" not in e.r and not e.r.get("non_tamil"):
            names = ", ".join(f"{c['language']} {c['form']}" for c in cognates[:3])
            d = Decision(Label.TAMIL, (self._cite(e, f"Dravidian cognates: {names}"),))
        if d is None or d.label == Label.UNCLEAR:
            d = self._asterisk(e, d) or d
        if d is None or (d.label in (Label.UNCLEAR, Label.FOREIGN_OR_HYBRID) and not d.parts):
            d = self._wiktionary(e, d) or d
        if (d is None or d.label == Label.UNCLEAR) and not (d and d.parts) and GRANTHA.search(e.stem) and not (
                d and self._asked_for_grantha(d)):
            d = self._grantha(e.stem)
        if d is None or d.label == Label.UNCLEAR and not d.parts and not d.evidence and d.waits_for <= {e.id}:
            d = self._first_letter(e) or d
        d = d or Decision(Label.UNCLEAR, waits_for=frozenset({e.id}))
        if d.label == Label.TAMIL and GRANTHA.search(e.stem) and not any(
                x.source == REVIEW and GRANTHA.search(x.entry) for x in d.evidence):
            # Asked by the owner (D-22). Once they settle ஜல்லி¹, words built on it follow.
            return Decision(Label.UNCLEAR, d.evidence, d.language, d.parts, frozenset({e.id}), GRANTHA_TAMIL)
        if other_meaning and d.label in (Label.FOREIGN, Label.HYBRID):
            d = Decision(d.label, d.evidence, d.language, d.parts, d.waits_for, other_meaning)
        return d

    def _first_letter(self, e: _Entry) -> Decision | None:
        """The last resort: no Tamil word begins like this (D-25)."""
        if not FIRST.match(e.stem) or SOUND.search(e.stem) or len(re.sub(SIGN, "", e.stem)) < 2 or re.match(
                r"\(?Onom|(?:Loc\. )?Expr\.", e.r.get("gloss", "")):
            return None
        native = (Label.TAMIL, Label.DRAVIDIAN)
        if any(self._look(j).label in native for w in self._longer(e.stem) for j in self.by_stem.get(w, ())):
            return None  # may be short for a Tamil word, as ரக்கை for இறக்கை
        return self._foreign_start(e.stem)

    @staticmethod
    def _longer(form: str) -> list[str]:
        """With the vowel that Tamil puts before such a letter: ரண்டு -> இரண்டு, ரக்கை -> இறக்கை."""
        return [v + w for v in "இஉஅ" for w in dict.fromkeys((form, re.sub("^ர", "ற", form)))]

    @staticmethod
    def _foreign_start(form: str) -> Decision:
        first = re.match(f".{SIGN}?", form)[0]
        return Decision(Label.FOREIGN, (Evidence("Spelling", form, f"no Tamil word begins with {first}"),))

    def _asked_for_grantha(self, d: Decision) -> bool:
        """It only waits for Grantha words that are on the owner's list (D-22)."""
        return bool(d.waits_for) and all(
            k in self.by_id and self._look(self.by_id[k]).check == GRANTHA_TAMIL for k in d.waits_for)

    def _dedr(self, e: _Entry) -> tuple[Decision | None, str]:
        hits = self.dedr_meaning.get(dedr_key(translit(e.stem)), [])
        same = [(n, f) for n, f, m in hits if m & e.first]
        if not same:
            same = [(n, f) for n, f, m in hits if m & e.meaning]
            if same and self._printed_foreign(e.r):
                # The Lexicon's word is a loan in its main meaning; only a later one is DEDR's.
                n, f = same[0]
                return Decision(Label.UNCLEAR, (
                    self._cite(e, f"from {e.r['origin'][0]['language']} {e.r['origin'][0].get('form', '')}".strip()),
                    self._cite_dedr(n, f)),
                    waits_for=frozenset({e.id}),
                    check=TWO_ORIGINS), ""
        if not same:
            others = "; ".join(f"DEDR {n}: {self._dedr_gloss(n, f) or 'no meaning given'}" for n, f, _ in hits[:3])
            return None, f"DEDR has the spelling with another meaning: {others}" if hits else ""
        native = [(n, f) for n, f in same if not self.dedr.entries[n].get("appendix")]
        n, f = (native or same)[0]
        record = self.dedr.entries[n]
        says = f"{f['form']}: {self._dedr_gloss(n, f)}{self._in_print(record)}"
        if not native:
            says += " (appendix: Indo-Aryan or other non-Dravidian origin)"
        elif note := record.get("indo_aryan_note"):
            says += f" / {note}"
        return Decision(Label.TAMIL if native else Label.FOREIGN,
                        (Evidence("DEDR", n, says, record.get("url", "")),)), ""

    @staticmethod
    def _same_word(e: _Entry, r: dict[str, Any]) -> bool:
        """First meanings only: Wiktionary often lists the meanings of several Lexicon words
        under one origin, as "pot" and "lotus" for சட்டி."""
        def opening(text: str) -> str:
            return re.split("[,;.(]", text.lower())[0].strip()

        return (r["pos"] == "verb") == e.verb and bool(
            _meaning(r["gloss"]) & e.first or opening(r["gloss"]) == opening(e.r.get("gloss", "")) != "")

    def _main(self, found: list[int]) -> int:
        """Which of the entries is the usual meaning: Wiktionary's first, or else the first listed.
        The Lexicon's numbers do not say; its ஒரு¹ is "sheep"."""
        for r in self.wiktionary.by_word.get(self.entries[found[0]].stem, ()):
            for n, i in enumerate(found):
                if self._same_word(self.entries[i], r):
                    return n
        return 0

    def _wiktionary(self, e: _Entry, d: Decision | None) -> Decision | None:
        same = [r for r in self.wiktionary.by_word.get(e.stem, ()) if self._same_word(e, r)]
        found = {o for r in same if (o := wiktionary_origin(r))}
        if len({label for label, _ in found}) != 1:
            return None
        r = next(r for r in same if wiktionary_origin(r))
        label, language = wiktionary_origin(r)
        if label != Label.FOREIGN and (GRANTHA.search(e.stem) or d and d.label == Label.FOREIGN_OR_HYBRID):
            return None  # the Lexicon's asterisk and the spelling say it is not Tamil
        return Decision(Label(label), (*(d.evidence if d else ()), self._cite_wiktionary(r)), language)

    @staticmethod
    def _printed_foreign(r: dict[str, Any]) -> bool:
        return r.get("certainty") in ("certain", "probable") and r["origin"][0].get("language") not in (
            "Tamil", *DRAVIDIAN_LANGUAGES)

    def _reference(self, e: _Entry, i: int) -> Decision | None:
        """"See X": no derivation is given because the variant's holds (IV.4)."""
        if "see" not in e.r or "origin" in e.r:
            return None
        found = [j for j in self._targets(e.r["see"]) if j != i]
        if not found:
            return None
        d = self._agree(found, e, f"which:{e.r['see']}", i)
        return Decision(d.label, (self._cite(e, f"see {e.r['see']}"), *d.evidence), d.language, d.parts, d.waits_for)

    def _printed(self, e: _Entry, i: int) -> Decision | None:
        r = e.r
        if r.get("certainty") not in ("certain", "probable"):
            return None
        members = r["origin"]
        # "< Pkt. x < Skt. y": the source's own source.
        further = [a["origin"][0] for a in r.get("also", ()) if a["certainty"] == "certain"]
        if len(members) == 1 and not r.get("compound") and further and further[-1].get("language") not in (
            "Tamil", *DRAVIDIAN_LANGUAGES, None
        ):
            members = [further[-1]]
        shown = " + ".join(" ".join(x for x in (m.get("language"), m.get("form")) if x) for m in r["origin"])
        prob = "probably " if r["certainty"] == "probable" else ""
        rest = " + …" if r.get("last_part_omitted") else ""
        evidence = [self._cite(e, f"{prob}from {shown}{rest}")]
        parts: list[Part] = []
        waits: set[str] = set()
        base: int | None = None

        def add(form: str, d: Decision, gloss: str = "") -> None:
            parts.append(Part(form, d.label, d.language, gloss))
            evidence.extend(x for x in d.evidence if x not in evidence)
            waits.update(d.waits_for)

        for m in members:
            language, form = m.get("language"), m.get("form", "")
            if language == "Tamil" and m.get("particle"):
                add(form, Decision(Label.TAMIL))
            elif language == "Tamil":
                found = [j for j in self._targets(form) if j != i]
                if e.verb and m is members[-1] and len(members) > 1 and not rest:  # a verb ends in a verb: "உண்டு + ஆ" is not "cow"
                    found = [j for j in found if self.entries[j].verb] or [j for j in self._targets(f"{form}-") if j != i]
                if found:
                    add(form, self._agree(found, e, f"which:{form}", i), self._part_gloss(found, e))
                elif dedr := self.dedr_meaning.get(dedr_key(translit(_head(form)[0]))):
                    n, f, _ = dedr[0]
                    add(form, Decision(Label.TAMIL, (self._cite_dedr(n, f),))
                        if len({x[0] for x in dedr}) == 1 and not self.dedr.entries[n].get("appendix")
                        else Decision(Label.UNCLEAR, waits_for=frozenset({f"which:{form}"})))
                else:  # no entry of its own; the Lexicon still calls it Tamil
                    add(form, self._grantha(form) if GRANTHA.search(form) else Decision(Label.TAMIL))
            elif language in DRAVIDIAN_LANGUAGES:
                add(form, Decision(Label.DRAVIDIAN, language=language))
            else:
                if r.get("compound") and m is members[0]:
                    base = self._base(e, language or "", form)
                add(form if base is None else self.entries[base].stem, Decision(Label.FOREIGN, language=language or ""),
                    "" if base is None else self._part_gloss([base], e))
        if r.get("last_part_omitted"):
            for form, found in self._omitted_parts(e, i):
                self._used_by[f"part:{form}"].add(i)
                if found:
                    add(self.entries[found[0]].stem, self._agree(found, e, f"part:{form}", i), self._part_gloss(found, e))
                else:
                    script = GRANTHA.search(e.stem) and re.search("[jśṣshš]", form)
                    add(form, self._reviewed(f"part:{form}", form) or self._grantha(form) if script
                        else self._reviewed(f"part:{form}", form) or Decision(Label.UNCLEAR, waits_for=frozenset({f"part:{form}"})))
        if base is not None and (own := self._look(base)).label == Label.TAMIL and any(x.source == "DEDR" for x in own.evidence) \
                and not {p.label for p in parts[1:]} & {Label.FOREIGN, Label.HYBRID, Label.FOREIGN_OR_HYBRID}:
            # DEDR comes first (D-17), so the part is what it is on its own: உரு "form" in உருவா-தல். With a second
            # loan the whole may have been borrowed as it stands (D-33).
            stem = self.entries[base].stem
            says = f"{stem} + …, with {stem} {prob}from {shown}. DEDR, which comes first, has {stem} as Dravidian"
            evidence = [self._cite(e, says), *own.evidence, *(x for x in evidence[1:] if x not in own.evidence)]
            parts[0] = Part(stem, own.label, gloss=parts[0].gloss)
        return self._combine(parts, evidence, waits)

    def _base(self, e: _Entry, language: str, form: str) -> int | None:
        """The Tamil spelling of a loan at the start of a compound, "rūpa + …": the word before the Lexicon's own first
        hyphen, if the Lexicon has that word from the same form. The one with a DEDR entry comes first."""
        first = _roman(e.r.get("translit", "").partition("-")[0])
        found = [j for j in self.by_printed.get((language, form), ()) if self.entries[j].stem != e.stem and len(first) > 1
                 and translit(self.entries[j].stem) == first]
        return min(found, key=lambda j: not self._dedr(self.entries[j])[0], default=None)

    def _part_gloss(self, found: list[int], e: _Entry) -> str:
        """What a part means, if one entry is meant: the first words of the Lexicon's gloss, else of DEDR's."""
        def weak(j: int) -> bool:
            return not re.search("த்தல்", self.entries[j].r["headword"])
        for keep in (lambda j: self.entries[j].verb and weak(j) if e.verb else True,
                     lambda j: not self.entries[j].r.get("supplement"), lambda j: bool(self.entries[j].meaning & e.meaning)):
            if len(found) > 1:
                found = [j for j in found if keep(j)] or found
        if len(found) != 1:
            return ""
        said = [self.entries[found[0]].r.get("gloss", "")]
        said += [x.says.partition(": ")[2] for x in self._look(found[0]).evidence if x.source == "DEDR"]
        return next((g for s in said if (g := re.split(r"[,;.:(]", s)[0].strip())), "")

    @staticmethod
    def _combine(parts: list[Part], evidence: list[Evidence], waits: set[str]) -> Decision:
        labels = {p.label for p in parts}
        language = ", ".join(dict.fromkeys(p.language for p in parts if p.language))
        native = labels & {Label.TAMIL, Label.DRAVIDIAN}
        foreign = labels & {Label.FOREIGN, Label.FOREIGN_OR_HYBRID}
        if Label.HYBRID in labels or (foreign and native):
            label = Label.HYBRID  # whatever the remaining parts turn out to be
        elif Label.UNCLEAR in labels:
            label = Label.UNCLEAR
        elif Label.FOREIGN_OR_HYBRID in labels:
            label = Label.FOREIGN_OR_HYBRID
        elif Label.FOREIGN in labels:
            label = Label.FOREIGN
        else:
            label = Label.DRAVIDIAN if Label.DRAVIDIAN in labels else Label.TAMIL
        return Decision(label, tuple(evidence), language, tuple(parts) if len(parts) > 1 else (),
                        frozenset(waits) if label not in SETTLED else frozenset())

    def _asterisk(self, e: _Entry, d: Decision | None) -> Decision | None:
        if e.r.get("supplement") or not 0 < e.page <= LAST_STARRED_PAGE:
            return None
        before = d.evidence if d else ()
        parts = d.parts if d else ()
        if e.r.get("non_tamil"):
            says = "marked with an asterisk: of non-Tamil origin, singly or in combination"
            return Decision(Label.FOREIGN_OR_HYBRID, (*before, self._cite(e, says)), parts=parts,
                            waits_for=(d.waits_for if d else None) or frozenset({e.id}))
        if e.r.get("origin_unread") or "origin" in e.r:
            return None  # accepted by the owner only where the Lexicon gives no origin (D-17)
        says = f"no asterisk, which marks every non-Tamil word up to page {LAST_STARRED_PAGE}"
        return Decision(Label.TAMIL, (*before, self._cite(e, says)), parts=parts)

    @staticmethod
    def _grantha(form: str) -> Decision:
        letters = "".join(dict.fromkeys(GRANTHA.findall(form)))
        return Decision(Label.FOREIGN, (Evidence("Spelling", form, f"Grantha letter {letters}".strip()),))

    # ---------- finding entries ----------

    def _targets(self, form: str) -> list[int]:
        """Entries a printed reference may mean. Without a number it is the only noun, or the
        only verb, of that spelling (Lexicon, I.20); the main part comes before the supplement."""
        stem, number, verb = _head(form)
        found = self.by_stem.get(stem, [])
        for keep in (
            lambda x: not number or x.number == number,
            lambda x: x.verb == verb,
            lambda x: not x.r.get("supplement"),
        ):
            found = [j for j in found if keep(self.entries[j])] or found
        return found

    def _agree(self, found: list[int], e: _Entry, question: str, user: int | None = None) -> Decision:
        """One answer for several homonyms: they agree, or the meaning picks some that do."""
        if user is not None:
            self._used_by[question].add(user)
        if reviewed := self._reviewed(question, question.partition(":")[2]):
            return reviewed
        for group in (found, [j for j in found if self.entries[j].meaning & e.meaning]):
            decisions = [self._look(j) for j in group]
            labels = {d.label for d in decisions}
            if len(labels) == 1:
                first = decisions[0]
                if first.label in SETTLED or len(group) == 1:
                    return first
        return Decision(Label.UNCLEAR, waits_for=frozenset({question}))

    def _omitted_parts(self, e: _Entry, i: int) -> list[tuple[str, list[int]]]:
        """Parts after the printed ones, from the Lexicon's own hyphens: "eli-p-pāṣāṇam"."""
        raw = [s for s in (_roman(x) for x in e.r.get("translit", "").strip("-").split("-")) if s]
        parts = [s for s in raw if not (len(s) == 1 and CONSONANT.match(s))]
        printed = [m for m in e.r["origin"] if "form" in m]
        for m in printed:  # drop what the printed members already cover
            want = translit(_head(m["form"])[0]) if m.get("language") == "Tamil" else None
            for k in range(1, len(parts)):
                if want and want in _as_first("".join(parts[:k])):
                    parts = parts[k:]
                    break
            else:
                parts = parts[1:]
        out: list[tuple[str, list[int]]] = []
        at = 0
        while at < len(parts):
            for end in range(len(parts), at, -1):
                form = "".join(parts[at:end])
                last = end == len(parts)
                spellings = _as_last(form) if last else [y for x in _as_last(form) for y in _as_first(x)]
                found = next((f for s in spellings if (f := self._lookup(s, i, last and e.verb))), [])
                if found:
                    break
            out.append((form, found))
            at = end
        return out

    def _lookup(self, roman: str, i: int = -1, verb: bool = False) -> list[int]:
        """Entries of a spelling. Nouns and verbs both count unless a verb is called for:
        in இடைசுருங்குபறை, சுருங்கு is "to shrink", not the noun from Sanskrit."""
        found = [j for j in self.by_roman.get(roman, ()) if j != i]
        if verb:
            found = [j for j in found if self.entries[j].verb] or found
        return [j for j in found if not self.entries[j].r.get("supplement")] or found

    # ---------- words the Lexicon does not list ----------

    def _unlisted(self, word: str) -> WordResult:
        if d := self._reviewed(f"word:{word}", word):
            return WordResult(word, d.label, (Sense(f"word:{word}", word, "", d),))
        hits = {n: f for n, f, _ in self.dedr_meaning.get(dedr_key(translit(word)), [])}
        if hits and not any(self.dedr.entries[n].get("appendix") for n in hits):
            d = Decision(Label.TAMIL, tuple(self._cite_dedr(n, f) for n, f in hits.items()))
            return WordResult(word, d.label, (Sense(f"word:{word}", word, "", d),), "matched by spelling only")
        if by_wiktionary := self._by_wiktionary(word):
            return by_wiktionary
        splits = self._splits(word)
        labels = {d.label for d in splits}
        if len(labels) == 1 and labels <= SETTLED:
            return WordResult(word, splits[0].label, (Sense(f"word:{word}", word, "", splits[0]),),
                              "not listed: split into listed words")
        if GRANTHA.search(word):
            d = self._grantha(word)
        elif self._starts_foreign(word):
            d = self._foreign_start(word)
        else:
            d = Decision(Label.UNCLEAR, waits_for=frozenset({f"word:{word}"}))
        return WordResult(word, d.label, (Sense(f"word:{word}", word, "", d),), "in none of the dictionaries")

    def _starts_foreign(self, word: str) -> bool:
        """Not for two letters or fewer: those are mostly endings written apart, as in "BBCயும்"."""
        if not FIRST.match(word) or SOUND.search(word) or len(re.sub(SIGN, "", word)) < 3:
            return False
        longer = (r for w in self._longer(word) if (r := self.decide(w)).senses[0].id in self.by_id)
        return not any(r.label in (Label.TAMIL, Label.DRAVIDIAN, Label.BY_MEANING) for r in longer)

    def _by_wiktionary(self, word: str) -> WordResult | None:
        """A word only Wiktionary lists, mostly a recent loan, with or without endings."""
        found, note = {word}, ""
        if word not in self.wiktionary.settling.values():
            settling = self.wiktionary.settling
            found = {settling[s, verb] for s, verb in strip(
                translit(word), lambda s, kind: (s, kind != "noun") in settling)}
            note = "ending removed"
        senses = []
        for w in sorted(found):
            for r in self.wiktionary.by_word[w]:
                o = wiktionary_origin(r)
                d = Decision(Label(o[0]), (self._cite_wiktionary(r),), o[1]) if o else Decision(
                    Label.UNCLEAR, waits_for=frozenset({f"word:{word}"}))
                senses.append(Sense(f"word:{word}", w, r["gloss"], d))
        return self._overall(word, senses, note) if senses else None

    def _splits(self, word: str) -> list[Decision]:
        """Two listed words with a joining letter or none; only the most even splits.

        Shorter parts match by accident too often; how far this can be trusted is in D-17.
        """
        w = translit(word)
        out: list[tuple[int, Decision]] = []
        for k in range(3, len(w) - 2):
            for cut in (k, k + 1):
                a, b = w[:k], w[cut:]
                if cut > k and not (w[k] in "yv" and not CONSONANT.match(a[-1]) or w[k] in "kctp" and b[:1] == w[k]):
                    continue
                if min(len(a), len(b)) < (5 if cut == k else 4):
                    continue
                left = next((f for s in _as_first(a) if (f := self._lookup(s))), [])
                right = next((f for s in _as_last(b) if (f := self._lookup(s))), [])
                if left and right:
                    blank = _Entry("", {}, word, "", False, 0)
                    ds = [self._agree(left, blank, f"part:{a}"), self._agree(right, blank, f"part:{b}")]
                    names = [self.entries[x[0]].stem for x in (left, right)]
                    out.append((min(len(a), len(b)), self._combine(
                        [Part(n, d.label, d.language) for n, d in zip(names, ds, strict=True)],
                        [x for d in ds for x in d.evidence], {q for d in ds for q in d.waits_for})))
        best = max((n for n, _ in out), default=0)
        return [d for n, d in out if n == best]
