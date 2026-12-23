"""TC-01 .. TC-06: the six benchmark entries from the theory brief."""

from decimal import Decimal

import pytest

from verchol import evaluate, lexeme_from_dict
from verchol.models import G5Class, Queue, Tag

QA = Queue.QUEUE_A_CONVERGENCE_AND_SUBSTRATE

CASES = [
    # id,     tag,                                       queue, score,  g5
    ("TC-01", Tag.CONVERGENT_NATIVE, QA, None, G5Class.COLLISION_DETECTED),
    ("TC-02", Tag.PURE_NATIVE_DRAVIDIAN, None, "5.00", G5Class.NO_COLLISION),
    ("TC-03", Tag.PURE_NATIVE_DRAVIDIAN_LATER_COMPOUND, None, None, G5Class.NO_COLLISION),
    ("TC-04", Tag.SUBSTRATE_CONVERGENT_NATIVE, QA, "4.65", G5Class.SUBSTRATE_REVERSE_BORROWING),
    ("TC-05", Tag.INDO_ARYAN_LOANWORD, None, None, G5Class.IA_LOAN_DEPENDENT),
    ("TC-06", Tag.SUBSTRATE_CONVERGENT_NATIVE, QA, "4.89", G5Class.SUBSTRATE_REVERSE_BORROWING),
]


@pytest.mark.parametrize("tc,tag,queue,score,g5", CASES)
def test_benchmark(seed_rows, tc, tag, queue, score, g5):
    top = evaluate(lexeme_from_dict(seed_rows[tc]))[0]
    assert top.tag == tag, top.reasons
    assert top.queue == queue
    assert top.gates.g5 == g5
    if score:
        assert top.score == Decimal(score)


def test_tc05_score_in_loan_band(seed_rows):
    assert evaluate(lexeme_from_dict(seed_rows["TC-05"]))[0].score < Decimal("1.50")


def test_tc04_has_two_ranked_hypotheses(seed_rows):
    evals = evaluate(lexeme_from_dict(seed_rows["TC-04"]))
    assert [e.hypothesis_rank for e in evals] == [1, 2]
    assert all(e.gates.s4 == Decimal("0.75") for e in evals)  # contracted cap


def test_tc03_is_later_compound_not_loan(seed_rows):
    top = evaluate(lexeme_from_dict(seed_rows["TC-03"]))[0]
    assert any(r.startswith("TB-03") for r in top.reasons)
