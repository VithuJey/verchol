"""What the Tamil Etymological Dictionary says, from the search service of its publisher.

செந்தமிழ்ச் சொற்பிறப்பியல் பேரகரமுதலி, Government of Tamil Nadu, https://sorkuvai.tn.gov.in.
Shown beside a word. A loan that it derives from Tamil is contested (DECISIONS.md D-19, D-27, D-29). One request for each word
asked about, kept in a file so it is not asked twice: the site has a daily limit.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

SOURCE = "Pavanar's school"
URL = "https://sorkuvai.tn.gov.in/api?q="


class Unavailable(Exception):
    """No answer now; asking later may work."""


@dataclass(frozen=True)
class Entry:
    headword: str
    meaning: str  # the English printed first
    origin: str  # the derivation in square brackets, as printed


def parse(answer: dict) -> list[Entry]:
    out = []
    for group in answer.get("list2") or []:
        for text in group["list"]:
            lines = [html.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ").strip()
                     for x in re.split(r"<BR>", text, flags=re.I)]
            lines = [x for x in lines if x]
            if not lines:
                continue
            english = [x.rstrip(".,; ") for x in lines[2:] if not re.search("[\u0b80-\u0bff]", x)
                       and re.search("[a-z]{3}", x)]
            whole = " ".join(lines[1:]).replace(");", ")")  # the site adds the semicolon
            # a derivation has an arrow, an equals sign or a plus, or names a language; other brackets are citations
            origins = [b.strip() for b in re.findall(r"\[(.+?)(?:\]|$)", whole)
                       if re.search(r"→|=|\+|–| - |Skt|வ\.|E\.|<|>", b)]
            origins = [re.sub(r"[-;,\s]+$", "", re.sub(r"\s+", " ", re.sub("-→", "→", x.replace("{}", "")))).strip()
                       for x in origins]  # {} stands where the site lost some letters
            head = re.match("[\u0b80-\u0bff]+[0-9௦]*", lines[0])
            out.append(Entry((head[0] if head else lines[0]).replace("௦", "0"), english[0] if english else "",
                             " / ".join(dict.fromkeys(origins))))
    return list(dict.fromkeys(out))


_OTHER = r"(?:Skt|Pkt|Pali|Pāli|Ar|Pers?|U|H|Hind|E|ME|Port|Fr|Dut|Mhr|Mar|வ)\."
_CITED = r"(?:வ\.\s*மொ\.\s*வ|த\.\s*வ|வ\.\s*வ|வே\.\s*க|தமி\.?\s*வ)\.?[\s\d,.]*"


def view(origin: str) -> str:
    """What a printed derivation says: "loan" into Tamil, "lent" from Tamil, "tamil", or "" if it can't be told.
    "குரு + நாடி" alone only names the parts of a word, not where they come from."""
    text = re.sub(_CITED, " ", re.sub(r"\([^()]*\)", " ", origin))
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


def _fetch(word: str) -> dict:
    with urlopen(Request(URL + quote(word), headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
        return json.load(r)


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
        return sorted(self._known.items())

    def known(self, word: str) -> list[Entry] | None:
        return self._known.get(word)

    def look_up(self, word: str) -> list[Entry]:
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
            f.write(json.dumps({"word": word, "entries": [vars(e) for e in entries]}, ensure_ascii=False) + "\n")
        return entries
