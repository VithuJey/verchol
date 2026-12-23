"""Strip inflections with ThamizhiMorph's lexicon-based models (needs foma's ``flookup``).

Its noun guesser (``guess/``) cuts words at random (நீரில் -> நீ), so its answers count
only when a dictionary lists the result and nothing better was found.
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
        self.guessers = sorted((Path(models) / "guess").glob("*.fst"))
        if not self.models:
            raise ValueError(f"no .fst models in {models}")
        if not shutil.which("flookup"):
            raise RuntimeError("flookup not found: install foma (apt install foma, brew install foma)")
        self._known: dict[tuple[bool, str], list[Analysis]] = {}

    def analyse(self, word: str) -> list[Analysis]:
        return self._cached(False, word)

    def prepare(self, words: list[str]) -> None:
        """Look many words up at once: starting ``flookup`` is what takes the time."""
        for guess in (False, True):
            self._known |= {(guess, w): a for w, a in self._run(self.guessers if guess else self.models, words).items()}

    def forget(self) -> None:
        self._known.clear()

    def guess(self, word: str) -> list[Analysis]:
        """Unlisted words, longest lemma first."""
        return sorted(self._cached(True, word), key=lambda a: -len(a.lemma))

    def _cached(self, guess: bool, word: str) -> list[Analysis]:
        if (guess, word) in self._known:
            return self._known[guess, word]
        return self._run(self.guessers if guess else self.models, [word])[word]

    @staticmethod
    def _run(models: list[Path], words: list[str]) -> dict[str, list[Analysis]]:
        found: dict[str, dict[Analysis, None]] = {w: {} for w in words}
        for model in models:
            out = subprocess.run(["flookup", str(model)], input="\n".join(words) + "\n", text=True,
                                 capture_output=True, check=True, timeout=30).stdout
            for line in out.splitlines():
                word, _, analysis = line.partition("\t")
                lemma, plus, features = analysis.partition("+")
                if plus and features != "?" and word in found:
                    found[word].setdefault(Analysis(lemma, features))
        return {w: list(a) for w, a in found.items()}
