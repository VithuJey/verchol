"""Weighted score, tie-breakers, substrate edge cases and queue routing.

Precedence (DECISIONS.md D-02): the gate results decide the tag and queue;
the 0-5 score is a confidence figure shown beside it. Score bands are used
only where the gates leave the outcome open.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from .config import DEFAULT_CONFIG, EngineConfig
from .gates import ZERO, score_gates
from .models import (
    Evaluation,
    G5Class,
    GateScores,
    Hypothesis,
    LexemeEvidence,
    Queue,
    Tag,
)

QA = Queue.QUEUE_A_CONVERGENCE_AND_SUBSTRATE
QB = Queue.QUEUE_B_ROOT_SUFFIX_BOUNDARY
QC = Queue.QUEUE_C_SEMANTIC_DIALECT
QD = Queue.QUEUE_D_HYBRID_LOAN

TWO_DP = Decimal("0.01")


def weighted_score(g: GateScores, cfg: EngineConfig = DEFAULT_CONFIG) -> Decimal:
    raw = (
        cfg.w_s2 * g.s2
        + cfg.w_s1 * g.s1
        + cfg.w_s4 * g.s4
        + cfg.w_s3 * g.s3
        + cfg.w_s5 * g.s5
    )
    return raw.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def classify(
    g: GateScores,
    h: Hypothesis,
    score: Decimal,
    cfg: EngineConfig = DEFAULT_CONFIG,
) -> tuple[Tag, Queue | None, list[str]]:
    reasons: list[str] = []
    g1 = g.s1 >= cfg.g1_pass
    g2 = g.s2 >= cfg.g2_pass
    ta_fail = g.t_a == ZERO
    tb_pass = g.t_b > ZERO

    # 1. Clear Indo-Aryan loan: no root family, no sister-language root, IA-dependent.
    if g.s1 == ZERO and ta_fail and g.g5 == G5Class.IA_LOAN_DEPENDENT:
        if tb_pass and h.suffix_native:
            reasons.append("TB-04 native suffix on non-Dravidian stem")
            return Tag.ADAPTED_LOANWORD, QD, reasons
        reasons.append("BAND-LOAN G1 & G2-TierA fail, IA_LOAN_DEPENDENT")
        return Tag.INDO_ARYAN_LOANWORD, None, reasons

    # 2. TB-04: native suffix attached to a non-Dravidian stem.
    if ta_fail and h.suffix_native:
        reasons.append("TB-04 native suffix on non-Dravidian stem")
        return Tag.ADAPTED_LOANWORD, QD, reasons

    # 3. Weak on both root signals and IA origin unclear.
    if g.g5 == G5Class.UNCLASSIFIED_SUBSTRATE_OR_LOAN:
        reasons.append("G5 UNCLASSIFIED: IA form lacks PIE root but no Dravidian root family")
        return Tag.UNCLASSIFIED_SUBSTRATE_OR_LOAN, QB, reasons

    # 4. Structural root priority: G1 and G2 pass.
    if g1 and g2:
        reasons.append("G1 & G2 PASS")

        # Contracted compounds always go to Queue A (EC-G5-03).
        contracted_qa = h.contracted
        if contracted_qa:
            reasons.append("EC-G5-03 contracted compound: s4 capped, route to Queue A")

        if g.g5 == G5Class.IA_LOAN_DEPENDENT:
            if cfg.neutral_mode:
                reasons.append("TB-01 (neutral) root family vs IA-dependent etymology: contested")
                return Tag.CONTESTED_ORIGIN, QA, reasons
            reasons.append("TB-01 (literal) structural root overrides IA dependency")
            return Tag.CONVERGENT_NATIVE, QA, reasons

        if g.g5 == G5Class.SUBSTRATE_REVERSE_BORROWING:
            if g.s2 >= cfg.reverse_native_min_s2:
                reasons.append("EC-G5-01 reverse borrowing with s2 >= 0.75")
                return Tag.SUBSTRATE_CONVERGENT_NATIVE, QA, reasons
            reasons.append("EC-G5-02 reverse borrowing with s2 < 0.75")
            return Tag.SUBSTRATE_AMBIGUOUS, QA, reasons

        if g.g5 == G5Class.COLLISION_DETECTED:
            reasons.append("TB-01 surface collision does not override structural root")
            return Tag.CONVERGENT_NATIVE, QA, reasons

        if g.g5 == G5Class.SUBSTRATE_AMBIGUOUS:
            reasons.append("G5 SUBSTRATE_AMBIGUOUS")
            return Tag.SUBSTRATE_AMBIGUOUS, QA, reasons

        # NO_COLLISION
        if g.s3 == Decimal("1.0") and g.s4 < Decimal("1.0") and not h.contracted:
            reasons.append("TB-03 concrete sense + strong root, no early attestation: later native coinage")
            return Tag.PURE_NATIVE_DRAVIDIAN_LATER_COMPOUND, None, reasons
        if score >= cfg.band_pure_native:
            reasons.append("BAND-PURE score >= 4.50, NO_COLLISION")
            return Tag.PURE_NATIVE_DRAVIDIAN, (QA if contracted_qa else None), reasons
        reasons.append("G1 & G2 pass but weak semantic grounding")
        return Tag.NEEDS_REVIEW, QC, reasons

    # 5. Reverse-borrowing edge case when G1/G2 do not both pass.
    if g.g5 == G5Class.SUBSTRATE_REVERSE_BORROWING:
        if g.s2 < cfg.reverse_ambiguous_max_s2:
            reasons.append("EC-G5-02 reverse borrowing with s2 < 0.40")
        else:
            reasons.append("EC-G5-02 reverse borrowing, G1/G2 not both passing")
        return Tag.SUBSTRATE_AMBIGUOUS, QA, reasons

    # 5b. Some native evidence, but not enough to pass G1 + G2, against an IA counterpart.
    #     A root in a single sister language gives s2 = 0.675 < 0.75, so it lands here:
    #     this is the symmetric "weak Dravidian root" check (DECISIONS.md D-01).
    if g.g5 in (G5Class.COLLISION_DETECTED, G5Class.SUBSTRATE_AMBIGUOUS, G5Class.IA_LOAN_DEPENDENT):
        reasons.append("WEAK-ROOT native evidence below G1/G2 pass against an IA counterpart")
        return Tag.CONTESTED_ORIGIN, QA, reasons

    # 6. Borderline: decide which reviewer queue.
    if g.s3 < Decimal("1.0") and g.s1 >= cfg.g1_pass and g.s2 >= cfg.g2_pass:
        reasons.append("BORDERLINE semantic/dialect conflict")
        return Tag.NEEDS_REVIEW, QC, reasons
    if score < cfg.band_loan:
        reasons.append("BAND-LOAN score < 1.50 but gates not conclusive")
        return Tag.NEEDS_REVIEW, QD, reasons
    reasons.append("BORDERLINE root/suffix boundary")
    return Tag.NEEDS_REVIEW, QB, reasons


def evaluate_hypothesis(
    ev: LexemeEvidence,
    h: Hypothesis,
    cfg: EngineConfig = DEFAULT_CONFIG,
    overrides: dict[str, Decimal] | None = None,
    g5_override: G5Class | None = None,
) -> Evaluation:
    g = score_gates(ev, h, cfg, overrides, g5_override)
    score = weighted_score(g, cfg)
    tag, queue, reasons = classify(g, h, score, cfg)
    return Evaluation(
        lexeme_id=ev.id,
        hypothesis_rank=h.rank,
        gates=g,
        score=score,
        tag=tag,
        queue=queue,
        reasons=tuple(reasons),
    )


def evaluate(ev: LexemeEvidence, cfg: EngineConfig = DEFAULT_CONFIG) -> list[Evaluation]:
    """Evaluate every hypothesis, best rank first. The first entry is the lexeme's result."""
    if not ev.hypotheses:
        raise ValueError(f"{ev.id}: no <root, suffix> hypothesis to evaluate")
    return [evaluate_hypothesis(ev, h, cfg) for h in sorted(ev.hypotheses, key=lambda h: h.rank)]
