"""
Tests of the truth programs and of the checker with small knowledge that is easy to follow.
"""

from __future__ import annotations

import random
from dataclasses import replace
from enum import Enum

import pytest

from answers import FaultKind
from chain_checker import ChainChecker
from chained_lots import ChainedLot
from failures import Plan
from form_writers import PythonWriter, RulesWriter
from slow_truth import SlowTruth
from small_knowledge import (
    act,
    cups,
    fact,
    limit,
    link,
    name,
    number_statements,
    take_back,
)
from statements import (
    CodeWord,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Statements,
)
from truth import Fault, Truth
from written_entries import PythonForm, RulesForm, WrittenEntry

# %% asking all programs


def read_as_rules(*, said: Statements) -> dict[int, WrittenEntry]:
    """
    :param said: What some entries say.
    :return: The entries, written as rules and read again.
    """
    text = RulesWriter().write(statements=said.by_number)
    return RulesForm.from_text(text=text).read_all()


def read_as_python(*, said: Statements) -> dict[int, WrittenEntry]:
    """
    :param said: What some entries say.
    :return: The entries, written as Python and read again.
    """
    text = PythonWriter().write(statements=said.by_number)
    return PythonForm.from_text(text=text, helpers={}).read_all()


def find_true_faults(*, said: Statements) -> set[tuple[FaultKind, frozenset[int]]]:
    """
    :param said: What some entries say.
    :return: The faults the fast truth program finds.
    """
    return {(one.kind, one.entries) for one in Truth(said=said).find_faults()}


# %% each fault by itself


class Faulty(Enum):
    """
    Entries that are wrong only when all of them are taken together, with the kind.
    """

    OPPOSITE_FACTS = (
        FaultKind.CONTRADICTION,
        [fact(station=1, bears=True), fact(station=1, bears=False)],
    )
    """
    Two facts about one station.
    """

    OPPOSITE_FACTS_TWO_LINKS_APART = (
        FaultKind.CONTRADICTION,
        [
            fact(station=1, bears=True),
            link(station=2, model=1),
            link(station=3, model=2),
            fact(station=3, bears=False),
        ],
    )
    """
    Two facts, of which one is inherited over two links.
    """

    TWO_PLANS_FOR_ONE_FAILURE_BEHIND_A_NAME = (
        FaultKind.CONTRADICTION,
        [
            name(station=None, word=CodeWord.ACORN, limits=(limit(above=9),)),
            act(station=1, plan=Plan.SAME_AGAIN, words=(CodeWord.ACORN,)),
            link(station=2, model=1),
            act(station=2, plan=Plan.LOOK_CLOSER, limits=(limit(above=12),)),
        ],
    )
    """
    Two rules, one inherited and with a name.
    """

    EXCEPTION_AT_THE_MODEL_COVERS_THE_RULE = (
        FaultKind.COVERED,
        [
            name(station=2, word=CodeWord.ACORN, limits=(limit(above=12),)),
            link(station=2, model=1),
            take_back(station=1, word=CodeWord.ACORN, limits=(limit(above=9),)),
        ],
    )
    """
    The exception is inherited, the rule is not.
    """

    LIMITS_EXCLUDE_EACH_OTHER_IN_ONE_RULE = (
        FaultKind.NEVER_APPLIES,
        [act(station=1, plan=Plan.SLOW, limits=(limit(above=9), limit(below=5)))],
    )
    """
    One rule with two limits.
    """

    LIMITS_EXCLUDE_EACH_OTHER_BEHIND_TWO_NAMES = (
        FaultKind.NEVER_APPLIES,
        [
            name(station=None, word=CodeWord.ACORN, limits=(limit(above=9),)),
            name(station=1, word=CodeWord.BASIL, words=(CodeWord.ACORN,)),
            act(
                station=1,
                plan=Plan.SLOW,
                limits=(limit(below=5),),
                words=(CodeWord.BASIL,),
            ),
        ],
    )
    """
    A limit that is reached over two names.
    """

    HARD_SQUEEZE_ON_WHAT_BREAKS_AT_THE_MODEL = (
        FaultKind.FORBIDDEN,
        [
            fact(station=1, bears=False),
            link(station=2, model=1),
            act(station=2, plan=Plan.SQUEEZE),
        ],
    )
    """
    A fact that is inherited.
    """


@pytest.mark.parametrize("case", Faulty)
def test_every_program_finds_a_fault_only_when_all_its_entries_are_there(case: Faulty):
    kind, statements = case.value
    said = number_statements(*statements)
    everything = frozenset(said.by_number)
    assert find_true_faults(said=said) == {(kind, everything)}
    assert SlowTruth(said=said).find_faults(stations=said.stations) == {
        everything: kind
    }
    for read in (read_as_rules, read_as_python):
        found = ChainChecker(entries=read(said=said)).find_faults()
        assert [(one.kind, one.entries) for one in found] == [(kind, everything)]
    for number in said.by_number:
        fewer = said.without(number=number)
        assert find_true_faults(said=fewer) == set()


class NearMiss(Enum):
    """
    Entries that look like faults and are none.
    """

    THE_LINK_SAYS_THAT_IT_IS_DIFFERENT = [
        fact(station=1, bears=True),
        link(station=2, model=1, exceptions=(cups(bears=False),)),
        fact(station=2, bears=False),
    ]
    """
    The link names an exception.
    """

    THE_RULE_ASKS_WHAT_THE_CUP_BEARS = [
        fact(station=1, bears=False),
        act(station=1, plan=Plan.SQUEEZE, bears=True),
        fact(station=2, bears=True),
    ]
    """
    Only what bears it is squeezed.
    """

    THE_EXCEPTION_TAKES_THE_NAME_BACK_WHERE_THE_PLANS_WOULD_DIFFER = [
        name(station=1, word=CodeWord.ACORN, limits=(limit(above=9),)),
        take_back(station=1, word=CodeWord.ACORN, limits=(limit(above=20),)),
        act(station=1, plan=Plan.SAME_AGAIN, words=(CodeWord.ACORN,)),
        act(station=1, plan=Plan.LOOK_CLOSER, limits=(limit(above=21),)),
    ]
    """
    Both plans never meet.
    """

    THE_EXCEPTION_LEAVES_SOMETHING_OF_THE_RULE = [
        name(station=2, word=CodeWord.ACORN, limits=(limit(above=9),)),
        link(station=2, model=1),
        take_back(station=1, word=CodeWord.ACORN, limits=(limit(above=12),)),
    ]
    """
    A part of the limits is left.
    """

    WHAT_HOLDS_HERE_DOES_NOT_HOLD_AT_THE_MODEL = [
        act(station=1, plan=Plan.SAME_AGAIN, limits=(limit(above=9),)),
        act(station=2, plan=Plan.LOOK_CLOSER, limits=(limit(above=9),)),
    ]
    """
    No link joins the two stations.
    """


@pytest.mark.parametrize("case", NearMiss)
def test_no_program_calls_a_near_miss_a_fault(case: NearMiss):
    said = number_statements(*case.value)
    assert find_true_faults(said=said) == set()
    assert SlowTruth(said=said).find_faults(stations=said.stations) == {}
    for read in (read_as_rules, read_as_python):
        assert ChainChecker(entries=read(said=said)).find_faults() == []


# %% many faults at once


def damage(*, said: Statement, draws: random.Random, stations: list[int]) -> Statement:
    """
    :param said: What an entry says.
    :param draws: Where the lots come from.
    :param stations: Stations it could be moved to.
    :return: The same with a limit turned round, with fewer conditions or at another
        station.
    """
    way = draws.randrange(3)
    if way == 0 and not isinstance(said, LinkStatement) and said.station is not None:
        return replace(said, station=draws.choice(stations))
    if not isinstance(said, (RuleStatement, ExceptionStatement)):
        return said
    conditions = said.conditions
    if way == 1:
        return replace(said, conditions=replace(conditions, ending=None, colours=()))
    turned = tuple(
        replace(one, is_above=not one.is_above) for one in conditions.limits[:1]
    )
    limits = (*turned, *conditions.limits[1:])
    return replace(said, conditions=replace(conditions, limits=limits))


@pytest.mark.parametrize("seed", [2, 3, 4, 5])
def test_programs_agree_on_a_damaged_family(practice_lot: ChainedLot, seed: int):
    draws = random.Random(seed)
    everything = Statements(by_number=practice_lot.drawn.statements)
    root = draws.choice(
        [one for one in everything.stations if one not in everything.links]
    )
    family = [
        one
        for one in everything.stations
        if root in [place for place, _ in everything.follow_links(station=one)]
    ]
    said = Statements(
        by_number={
            number: damage(said=one, draws=draws, stations=family)
            if draws.random() < 0.1
            else one
            for number, one in everything.by_number.items()
            if one.station in family
        }
    )
    truth = Truth(said=said)
    faults: list[Fault] = truth.find_faults()
    slow = SlowTruth(said=said).find_faults(stations=said.stations)
    checked = ChainChecker(entries=read_as_rules(said=said)).find_faults()
    assert len(faults) > 5
    assert {(one.kind, one.ends, one.depth) for one in faults} == {
        (one.kind, one.ends, len(one.entries)) for one in checked
    }
    assert {(one.kind, one.depth) for one in faults} == {
        (kind, len(entries)) for entries, kind in slow.items()
    }


# %% names that need themselves


def test_name_that_needs_itself_is_noticed():
    said = number_statements(
        name(station=1, word=CodeWord.ACORN, words=(CodeWord.BASIL,)),
        name(station=1, word=CodeWord.BASIL, words=(CodeWord.ACORN,)),
    )
    assert Truth(said=said).views[1].has_circle


def test_checker_reports_names_that_need_each_other():
    said = number_statements(
        name(station=1, word=CodeWord.ACORN, words=(CodeWord.BASIL,)),
        name(station=1, word=CodeWord.BASIL, words=(CodeWord.ACORN,)),
    )
    found = ChainChecker(entries=read_as_rules(said=said)).find_faults()
    assert {(one.kind, one.entries) for one in found} == {
        (FaultKind.NEVER_APPLIES, frozenset({1, 2}))
    }


def test_checker_reports_a_name_that_needs_itself():
    said = number_statements(
        name(station=1, word=CodeWord.ACORN, words=(CodeWord.ACORN,))
    )
    [found] = ChainChecker(entries=read_as_rules(said=said)).find_faults()
    assert found.entries == {1}
