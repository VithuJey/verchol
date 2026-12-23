"""Remove endings with ThamizhiMorph's lexicon-based models. Optional: needs foma's ``flookup``.

``endings.py`` finds far more words; this one is surer about pronouns and irregular verbs (D-18).
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Analysis:
    lemma: str  # கடல்
    features: str  # noun+pl+nom


class ThamizhiMorph:
    def __init__(self, models: str | Path):
        self.models = sorted(Path(models).glob("*.fst"))
        if not self.models:
            raise ValueError(f"no .fst models in {models}")
        if not shutil.which("flookup"):
            raise RuntimeError("flookup not found: install foma (apt install foma, brew install foma)")
        self._known: dict[str, list[Analysis]] = {}

    def analyse(self, word: str) -> list[Analysis]:
        return self._known[word] if word in self._known else self._run([word])[word]

    def prepare(self, words: list[str]) -> None:
        """Look many words up at once: starting ``flookup`` is what takes the time."""
        self._known |= self._run(words)

    def forget(self) -> None:
        self._known.clear()

    def _run(self, words: list[str]) -> dict[str, list[Analysis]]:
        found: dict[str, dict[Analysis, None]] = {w: {} for w in words}
        for model in self.models:
            out = subprocess.run(["flookup", str(model)], input="\n".join(words) + "\n", text=True,
                                 capture_output=True, check=True, timeout=30).stdout
            for line in out.splitlines():
                word, _, analysis = line.partition("\t")
                lemma, plus, features = analysis.partition("+")
                if plus and features != "?" and word in found:
                    found[word].setdefault(Analysis(lemma, features))
        return {w: list(a) for w, a in found.items()}
