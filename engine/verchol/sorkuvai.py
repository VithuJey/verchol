"""What the Tamil Etymological Dictionary says, from the search service of its publisher.

செந்தமிழ்ச் சொற்பிறப்பியல் பேரகரமுதலி, Government of Tamil Nadu, https://sorkuvai.tn.gov.in.
Shown beside a word. A loan that it derives from Tamil is contested (DECISIONS.md D-19, D-27, D-29). One request for each word
asked about, kept in a file so it is not asked twice: the site has a daily limit.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

SOURCE = "Sorkuvai"  # its name on the page, chosen by the owner (D-34)
SITE = "https://sorkuvai.tn.gov.in/"
URL = SITE + "api?q="


class Unavailable(Exception):
    """No answer now; asking later may work."""


@dataclass(frozen=True)
class Entry:
    headword: str
    meaning: str  # the English printed first
    origin: str  # the derivation in square brackets, as printed
    more: str = ""  # its other meanings in English, with " / " between them
    see: str = ""  # the entry it sends the reader to
    why: str = ""  # what is printed after the derivation: the argument for it

    @property
    def later(self) -> list[str]:
        return self.more.split(" / ") if self.more else []


_TAMIL = "[\u0b80-\u0bff]"
_LANGUAGE = r"(?:Skt|Pkt|Pali|Pāli|Ar|Arab|Pers?|U|H|Hind|E|ME|Port|Fr|Dut|Mhr|Mar|Ma|Ka|Te|Tu|L|Gk?|M|K|T)\."
_SEE = re.compile(rf"(?:^|[;:.,)])\s*(?:\d+\.\s*)?({_TAMIL}+)\s*(\d*)(?:-{_TAMIL}+)?\s*பார்க்க")


def _english(line: str) -> str:
    """The English of a line. "வேலமரம்; tree (சா.அக)" can stand in one, with the source in Tamil."""
    line = re.sub(rf"\([^()]*{_TAMIL}[^()]*\)", " ", line)
    line = re.sub(rf"^.*{_TAMIL}", "", line).replace("{}", "")
    line = re.sub(r"\s+", " ", re.sub(r"^[\s\d;:.,)\]'’”]+", "", line)).rstrip(".,;: ")
    if re.match(_LANGUAGE, line) or re.search(r"(?i:(?:^|;)\s*see)\b", line):
        return ""
    return line if re.search("[a-z]{3}", re.sub(r"\([^()]*\)", "", line)) else ""  # not "(aux.)" alone


def parse(answer: dict) -> list[Entry]:
    out = []
    for group in answer.get("list2") or []:
        for text in group["list"]:
            lines = [html.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ").strip()
                     for x in re.split(r"<BR>", text, flags=re.I)]
            lines = [x for x in lines if x]
            if not lines:
                continue
            body = lines[2:]
            before = body[:next((i for i, x in enumerate(body) if x.startswith("[")), None)]
            english = list(dict.fromkeys(filter(None, map(_english, before)))) or [
                x.rstrip(".,; ") for x in body if not re.search(_TAMIL, x) and _english(x)][:1]
            whole = " ".join(lines[1:]).replace(");", ")")  # the site adds the semicolon
            # a derivation has an arrow, an equals sign or a plus, or names a language; other brackets are citations
            found = [m for m in re.finditer(r"\[(.+?)(?:\]|$)", whole)
                     if re.search(r"→|=|\+|–| - |Skt|வ\.|E\.|<|>", m[1])]
            origins = [m[1].strip() for m in found]
            origins = [re.sub(r"[-;,\s]+$", "", re.sub(r"\s+", " ", re.sub("-→", "→", x.replace("{}", "")))).strip()
                       for x in origins]  # {} stands where the site lost some letters
            why = re.sub(r"\s+", " ", re.sub(r"^[\s.,;\]]+", "", whole[found[-1].end():])).strip() if found else ""
            see = None if found else next(filter(None, map(_SEE.search, before)), None)
            head = re.match("[\u0b80-\u0bff]+[0-9௦]*", lines[0])
            out.append(Entry((head[0] if head else lines[0]).replace("௦", "0"), english[0] if english else "",
                             " / ".join(dict.fromkeys(origins)), " / ".join(english[1:]), see[1] + see[2] if see else "",
                             why if re.search(rf"{_TAMIL}.{{24}}", why) and not re.match(rf"{_TAMIL}+\d*\s*பார்க்க", why) else ""))
    return list(dict.fromkeys(out))


def follow(entries: list[Entry], known: Callable[[str], list[Entry] | None]) -> list[Entry]:
    """With "see ஆய்தம்2" replaced by that entry, where nothing else is printed (DECISIONS.md D-32)."""
    out = []
    for e in entries:
        found = []
        if e.see and not e.meaning:
            word = e.see.rstrip("0123456789")
            found = [x for x in known(word) or () if x.headword == e.see or e.see == word == x.headword.rstrip("0123456789")]
        out += found or [e]
    return list(dict.fromkeys(out))


_OTHER = r"(?:Skt|Pkt|Pali|Pāli|Ar|Pers?|U|H|Hind|E|ME|Port|Fr|Dut|Mhr|Mar|வ)\."
_CITED = r"(?:வ\.\s*மொ\.\s*வ|த\.\s*வ|வ\.\s*வ|வே\.\s*க|தமி\.?\s*வ)\.?[\s\d,.]*"


def view(origin: str) -> str:
    """What a printed derivation says: "loan" into Tamil, "lent" from Tamil, "tamil", or "" if it can't be told.
    "குரு + நாடி" alone only names the parts of a word, not where they come from."""
    text = re.sub(_CITED, " ", re.sub(r"\([^()]*\)", " ", origin))
    if re.match(rf"\s*({_TAMIL}+)\d*\s*→\s*\1(?:-\S*|\d*)[\s.]*$", text):  # "வெகு → வெகு-த்தல்", "கருடன்1 → கருடன்2": the same word
        return ""
    if re.search(rf"^\s*{_OTHER}|→\s*த\.", text):
        return "loan"
    if re.search(rf"→\s*{_OTHER}", text):
        return "lent"
    if re.search(_OTHER, text):
        return ""
    tamil = "[\u0b80-\u0bff]"
    return "tamil" if re.search(rf"{tamil}[^→–]*(?:→|–|\s-\s)[^→–]*{tamil}|{tamil}\s*=\s*\S*{tamil}", text) else ""


def start(origin: str) -> str:
    """The word that a derivation starts from: சமம் of "சமம் → சமர்"."""
    found = re.search("[\u0b82-\u0bd7]+", re.sub(r"\([^()]*\)", " ", origin))
    return found[0] if found else ""


def whole(e: Entry) -> bool:
    """Whether it derives the word as a whole, "பெரு(மை) → பெருமிதம்", and does not put it together from parts."""
    word = e.headword.rstrip("0123456789")
    return "+" not in e.origin and bool(re.search(rf"→\s*{re.escape(word)}(?![\u0b80-\u0bff])", e.origin))


def page(word: str) -> str:
    """Its page on the dictionary's own site."""
    return f"{SITE}?q={quote(word.rstrip('0123456789'))}&l=en"


def _fetch(word: str) -> dict:
    with urlopen(Request(URL + quote(word), headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
        return json.load(r)


def record(word: str, entries: list[Entry]) -> str:
    """The line that is kept, without the empty extras."""
    return json.dumps({"word": word, "entries": [
        {k: v for k, v in vars(e).items() if v or k in ("headword", "meaning", "origin")} for e in entries]}, ensure_ascii=False) + "\n"


class EtymologicalDictionary:
    def __init__(self, cache: str | Path, fetch=_fetch):
        self.path, self.fetch = Path(cache), fetch
        self._known: dict[str, list[Entry]] = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    self._known[r["word"]] = [Entry(**e) for e in r["entries"]]

    def all(self) -> list[tuple[str, list[Entry]]]:
        return [(word, follow(entries, self._known.get)) for word, entries in sorted(self._known.items())]

    def known(self, word: str) -> list[Entry] | None:
        return follow(self._known[word], self._known.get) if word in self._known else None

    def look_up(self, word: str) -> list[Entry]:
        """Its entries, and those they send the reader to."""
        def target(other: str) -> list[Entry] | None:
            try:
                return self._ask(other)
            except Unavailable:  # the word's own entries are here, so show those
                return None
        return follow(self._ask(word), target)

    def _ask(self, word: str) -> list[Entry]:
        if word in self._known:
            return self._known[word]
        try:
            answer = self.fetch(word)
        except (OSError, ValueError) as e:
            raise Unavailable("The dictionary site did not answer. Try again later.") from e
        status = answer.get("status")
        if status == "Limit Exceeded":
            raise Unavailable("The dictionary site's daily limit is used up. Try again tomorrow.")
        if status not in ("Success", "No Result Found", "Invalid Input"):
            raise Unavailable("The dictionary site gave an answer that could not be read.")
        return self.keep(word, parse(answer))

    def keep(self, word: str, entries: list[Entry]) -> list[Entry]:
        self._known[word] = entries
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(record(word, entries))
        return entries
