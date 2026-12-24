"""What English Wiktionary's editors marked as the origin of a Tamil word (DECISIONS.md D-20).

The third source, after DEDR and the Madras Tamil Lexicon. Settles nothing where the text hedges,
the word is built from parts, or the only origin given is an earlier stage of Tamil.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from .translit import translit

SOURCE = "Wiktionary"
EARLIER_TAMIL = {"Tamil", "Old Tamil", "Middle Tamil"}
ANCESTORS = {"Dravidian", "Proto-Dravidian", "Proto-South Dravidian", "Proto-South Dravidian I"}
SISTERS = {"Telugu", "Old Telugu", "Kannada", "Old Kannada", "Malayalam", "Tulu"}


def origin(record: dict[str, Any]) -> tuple[str, str] | None:
    """("tamil" | "other_dravidian" | "foreign", language), or None if nothing is settled."""
    if record.get("doubtful") or record.get("built"):
        return None
    languages = [o["language"] for o in record.get("origin", ())]
    foreign = [x for x in languages if x not in EARLIER_TAMIL | ANCESTORS | SISTERS]
    if foreign:
        return None if ANCESTORS & set(languages) else ("foreign", foreign[0])
    if ANCESTORS & set(languages):
        return "tamil", ""
    borrowed = [o["language"] for o in record.get("origin", ()) if o["language"] in SISTERS and o["how"] != "inherited"]
    return ("other_dravidian", borrowed[0]) if borrowed else None


class Wiktionary:
    def __init__(self, records: list[dict[str, Any]]):
        self.by_word: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.settling: dict[tuple[str, bool], str] = {}  # (transliteration, is it a verb) -> word
        for r in records:
            self.by_word[r["word"]].append(r)
            if origin(r):
                self.settling[translit(r["word"]), r["pos"] == "verb"] = r["word"]

    @classmethod
    def load(cls, directory: str | Path) -> Wiktionary:
        with (Path(directory) / "wiktionary.jsonl").open(encoding="utf-8") as f:
            return cls([json.loads(line) for line in f])
