"""Engine configuration. Weights and thresholds come from the theory brief (v1.2)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

D = Decimal


@dataclass(frozen=True)
class EngineConfig:
    # Score_5(w) = 1.30 s2 + 1.15 s1 + 0.95 s4 + 0.85 s3 + 0.75 s5
    w_s2: Decimal = D("1.30")
    w_s1: Decimal = D("1.15")
    w_s4: Decimal = D("0.95")
    w_s3: Decimal = D("0.85")
    w_s5: Decimal = D("0.75")

    # s2 = 0.65 tA + 0.35 tB
    w_ta: Decimal = D("0.65")
    w_tb: Decimal = D("0.35")

    # Gate pass thresholds (the brief says "PASS" without numbers; see DECISIONS.md D-03)
    g1_pass: Decimal = D("0.5")
    g2_pass: Decimal = D("0.75")

    # Score bands
    band_pure_native: Decimal = D("4.50")
    band_loan: Decimal = D("1.50")

    # EC-G5-01 / EC-G5-02 thresholds on s2
    reverse_native_min_s2: Decimal = D("0.75")
    reverse_ambiguous_max_s2: Decimal = D("0.40")

    # Contracted compounds cap s4 (EC-G5-03)
    contracted_s4_cap: Decimal = D("0.75")

    # Neutral mode (default ON). When False, TB-01 is applied literally: a word that
    # passes G1 and G2 is never given a loan or contested tag, even when G5 finds a
    # Tamil form explained by an IA word with a clear PIE root. See DECISIONS.md D-01.
    neutral_mode: bool = True


DEFAULT_CONFIG = EngineConfig()
BRIEF_LITERAL_CONFIG = EngineConfig(neutral_mode=False)
