"""Strip inflections with ThamizhiMorph's lexicon-based models (needs foma's ``flookup``).

Its "guess" models are not used: they split words at random (நீரில் -> நீ).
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

    def analyse(self, word: str) -> list[Analysis]:
        found: dict[Analysis, None] = {}
        for model in self.models:
            out = subprocess.run(["flookup", str(model)], input=word + "\n", text=True,
                                 capture_output=True, check=True, timeout=30).stdout
            for line in out.splitlines():
                _, _, analysis = line.partition("\t")
                lemma, plus, features = analysis.partition("+")
                if plus and features != "?":
                    found.setdefault(Analysis(lemma, features))
        return list(found)
