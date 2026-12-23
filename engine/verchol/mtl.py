"""Second opinion from extracted Madras Tamil Lexicon records (``data/mtl/*.jsonl``).

Report only: ``flags`` states what the Lexicon prints about a word and its root.
It never changes evidence or a gate score (DECISIONS.md D-14). Record format:
``scripts/extract_mtl.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .models import LexemeEvidence


def word_key(form: str) -> str:
    """Bare word: no homonym number, no bracketed variant, no infinitive ending."""
    form = re.sub(r"[¹²³⁴⁵⁶⁷⁸⁹⁰\s]|\([^)]*\)|\[[^\]]*\]", "", form)
    stem, _, ending = form.partition("-")
    return stem + ending if ending == "மை" else stem


def _name(r: dict[str, Any]) -> str:
    """Headword; the supplement numbers its homonyms afresh, so it is named."""
    return r["headword"] + (" (supplement)" if r.get("supplement") else "")


def _origin(r: dict[str, Any]) -> str:
    """The first origin as printed: "certain Sanskrit samudra"."""
    if "origin" not in r:
        if r.get("origin_unread"):
            return "origin printed but unread"
        return f"see {r['see']}" if "see" in r else "no origin given"
    head = r["origin"][0]
    more = " +" if r.get("compound") else ""
    return " ".join(x for x in (r["certainty"], head.get("language"), head.get("form")) if x) + more


class MtlLexicon:
    def __init__(self, records: list[dict[str, Any]]):
        self.records = records
        self.by_word: dict[str, list[dict[str, Any]]] = {}
        self.by_root: dict[str, dict[str, list[str]]] = {}
        for r in records:
            self.by_word.setdefault(word_key(r["headword"]), []).append(r)
            head = (r.get("origin") or [{}])[0]
            if (
                head.get("language") == "Tamil"
                and "form" in head
                and r["certainty"] in ("certain", "probable")
                and not head.get("id_suspect")
            ):
                words = self.by_root.setdefault(word_key(head["form"]), {}).setdefault(head["form"], [])
                if _name(r) not in words:
                    words.append(_name(r))

    @classmethod
    def load(cls, path: str | Path) -> MtlLexicon:
        p = Path(path)
        files = sorted(p.glob("*.jsonl")) if p.is_dir() else [p]
        records = [json.loads(line) for f in files
                   for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not records:
            raise ValueError(f"no Lexicon records in {p}")
        return cls(records)

    def find(self, word: str) -> list[dict[str, Any]]:
        """Every entry for a word in Tamil script, homonyms included."""
        return list(self.by_word.get(word_key(word), []))

    def sharing_root(self, root: str) -> dict[str, list[str]]:
        """Words the Lexicon derives from ``root``, compounds included, by the root as printed.

        Homonymous roots (பூ- "blossom", பூ³ "flower") stay apart: joining them is a
        linguistic call. Doubtful origins and mere comparisons are left out.
        """
        return {k: list(v) for k, v in self.by_root.get(word_key(root), {}).items()}

    def flags(self, ev: LexemeEvidence) -> dict[int, tuple[str, ...]]:
        """Per hypothesis rank: the word's printed origins (Gate 5), the root's family (Gate 1)."""
        word = ev.form
        for i in ev.inflections:
            word = word.removesuffix(i.strip("-"))
        about = tuple(
            f"MTL:{_name(r)}: {_origin(r)}" + (" [marked non-Tamil]" if r.get("non_tamil") else "")
            for r in self.find(word)
        ) or ("MTL_NOT_FOUND",)
        out = {}
        for h in ev.hypotheses:
            family = self.sharing_root(h.root)
            counts = ", ".join(f"{k} {len(v)}" for k, v in family.items()) or "none"
            out[h.rank] = about + (f"MTL_SHARING_ROOT:{counts}",)
        return out
