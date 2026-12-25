"""
Tests of the drawn lots, of the forms in which their entries are written, and of the
deciding.
"""

from __future__ import annotations

from collections import Counter

import pytest

from answers import NoPlan
from chained_deciding import ChainedDecider, PythonDecider, RulesDecider
from chained_lots import ChainedLot, KnowledgeSize
from chains import Order
from form_writers import FormWriter, PythonWriter, RulesWriter
from known_entries import Style
from statements import LinkStatement
from truth import Fault

# %% what was drawn


@pytest.mark.parametrize("size", KnowledgeSize)
def test_knowledge_has_the_size_it_is_named_after(
    practice_lot: ChainedLot, size: KnowledgeSize
):
    assert len(practice_lot.take(size=size)) == size


def test_planted_faults_are_exactly_what_is_wrong(practice_lot: ChainedLot):
    truth = practice_lot.make_truth(size=KnowledgeSize.SMALL)
    assert set(truth.find_faults()) == set(practice_lot.drawn.faults)


def test_every_kind_is_planted_as_often_as_ordered(practice_lot: ChainedLot):
    planted = Counter((one.kind, one.depth) for one in practice_lot.drawn.faults)
    assert planted == Counter((one.kind, one.depth) for one in Order.list_all())


def test_deep_faults_need_a_link_between_stations(practice_lot: ChainedLot):
    said = practice_lot.drawn.statements
    deep = [fault for fault in practice_lot.drawn.faults if fault.depth > 2]
    assert all(
        any(isinstance(said[one], LinkStatement) for one in fault.entries)
        for fault in deep
    )


def test_clashing_entries_lie_a_quarter_of_the_knowledge_apart(
    practice_lot: ChainedLot,
):
    for size in KnowledgeSize:
        places = {
            entry.number: place
            for place, entry in enumerate(practice_lot.take(size=size))
        }
        for fault in practice_lot.drawn.faults:
            if fault.depth > 1:
                first, last = sorted(places[one] for one in fault.ends)
                assert last - first >= size // 4


def test_each_newcomer_brings_exactly_its_own_fault(practice_lot: ChainedLot):
    for newcomer in practice_lot.drawn.newcomers:
        truth = practice_lot.make_truth(
            size=KnowledgeSize.SMALL, newcomer=newcomer.number
        )
        brought: set[Fault] = {newcomer.fault} if newcomer.fault else set()
        assert set(truth.find_faults()) == {*practice_lot.drawn.faults, *brought}


def test_half_of_the_entries_are_everyday_sentences(practice_lot: ChainedLot):
    styles = Counter(entry.style for entry in practice_lot.entries)
    assert abs(styles[Style.STRICT] - styles[Style.EVERYDAY]) <= 1


def test_drawn_failures_have_the_ordered_answers(practice_lot: ChainedLot):
    cases = practice_lot.drawn.cases
    answers = [case.decision.answer for case in cases]
    assert len(cases) == 48
    assert answers.count(NoPlan.NOT_CERTAIN) == 16


# %% saving


def test_lot_survives_being_saved(practice_lot: ChainedLot, tmp_path, monkeypatch):
    monkeypatch.setattr(
        ChainedLot,
        "find_path",
        staticmethod(lambda *, lot_number: tmp_path / f"lot_{lot_number}.json"),
    )
    practice_lot.save()
    assert ChainedLot.load(lot_number=practice_lot.lot_number) == practice_lot


# %% deciding


@pytest.mark.parametrize(
    ("writer", "decider"),
    [(PythonWriter(), PythonDecider), (RulesWriter(), RulesDecider)],
)
def test_written_forms_decide_failures_as_the_truth_does(
    practice_lot: ChainedLot, writer: FormWriter, decider: type[ChainedDecider]
):
    said = practice_lot.make_truth(size=KnowledgeSize.SMALL).said.by_number
    knowledge = decider(text=writer.write(statements=said))
    asked = practice_lot.drawn.cases[::6]
    assert [
        knowledge.decide(station=case.found.station, failure=case.found.failure)
        for case in asked
    ] == [case.decision.answer for case in asked]
