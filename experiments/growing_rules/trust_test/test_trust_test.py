"""
Tests of the parts of the trust test that no language model decides.
"""

from __future__ import annotations

import ast
import itertools
import json

import pytest

from check import EntryChecker, Finding
from entries import Demand, Entry, EntryClass, Limit, Lot, Situation
from exceptions import NotReadableError, UnusableKnowledgeError
from failures import Colour, Ending, Failure, ObjectKind, Plan
from forms import PythonSource, Rule, RuleKnowledge, RuleTree
from krrood.entity_query_language.factories import variable
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
)
from krrood.entity_query_language.rdr.guard_condition import GuardCondition
from judging import QuestionClass, QuestionMaker
from possible_failures import Condition, PossibleFailures
from prepare import find_lot_path
from program_answers import ProgramAnswerer
from reading import ConditionReader
from saved import SavedKnowledge

# %% helpers


def read(*, text: str) -> Condition:
    """
    :param text: A condition on ``failure``.
    :return: The condition as the checker sees it.
    """
    return ConditionReader(failure_name="failure").read(
        node=ast.parse(text, mode="eval").body
    )


def make_failure(**measured) -> Failure:
    """
    :param measured: What differs from a cup that slid out.
    :return: The failure.
    """
    usual = {
        "number": 1,
        "kind": ObjectKind.CUP,
        "colour": Colour.RED,
        "ending": Ending.SLID_OUT,
        "seen_at_x": 600.0,
        "seen_at_y": 0.0,
        "seen_at_z": 0.0,
        "cameras_apart": 2.0,
        "fingers_off": 1.0,
    }
    return Failure(**usual | measured)


# %% what can be true


@pytest.mark.parametrize(
    "text, is_possible",
    [
        ("failure.fingers_off > 6 and failure.fingers_off < 3", False),
        ("failure.fingers_off > 3 and failure.fingers_off < 6", True),
        ("failure.fingers_off > 3 and failure.fingers_off <= 3", False),
        ("and_(failure.fingers_off >= 3, failure.fingers_off <= 3)", True),
        (
            "failure.kind == ObjectKind.DRAWER and failure.height_on_place > 1",
            False,
        ),
        (
            "failure.kind == ObjectKind.CUP and failure.ending == Ending.DID_NOT_MOVE",
            False,
        ),
        ("failure.load_after_lift is None and failure.load_after_lift > 1", False),
        (
            "failure.colour in (Colour.RED, Colour.BLUE) and "
            "failure.colour not in (Colour.RED, Colour.BLUE, Colour.GREY)",
            False,
        ),
        ("not (failure.fingers_off > 3) and failure.fingers_off > 2", True),
        ("not_(failure.load_after_lift > 3) and failure.load_after_lift > 3", False),
        ("not (failure.fingers_off > 3 or failure.fingers_off <= 3)", False),
        ("1 < failure.fingers_off < 0.5", False),
        ("not (failure.fingers_off == None)", True),
    ],
)
def test_search_finds_whether_a_condition_can_be_true(text, is_possible):
    example = PossibleFailures().find_example(conditions=[read(text=text)])
    assert (example is not None) == is_possible


def test_example_makes_the_condition_true():
    text = (
        "failure.kind == ObjectKind.DRAWER and (failure.moved_when_pushed > 7 or "
        "failure.cameras_apart > 90) and not failure.fingers_off < 4"
    )
    example = PossibleFailures().find_example(conditions=[read(text=text)])
    assert example.kind is ObjectKind.DRAWER and example.fingers_off >= 4
    assert (example.moved_when_pushed or 0) > 7 or example.cameras_apart > 90


def test_comparison_with_an_unreadable_side_is_refused():
    with pytest.raises(NotReadableError):
        read(text="failure.fingers_off > failure.cameras_apart + 1")


# %% reading functions


def test_function_with_several_ways_is_read():
    source = """
def entry_1(failure):
    is_red = failure.colour == Colour.RED
    if failure.kind != ObjectKind.CUP:
        return None
    if is_red and failure.fingers_off < 3:
        return "SLOW"
    return "SQUEEZE" if failure.fingers_off > 9 else None
"""
    plans = PythonSource(text=source).read_plans(name="entry_1")
    assert set(plans) == {Plan.SLOW, Plan.SQUEEZE}
    search = PossibleFailures()
    drawer = read(text="failure.kind == ObjectKind.DRAWER")
    blue = read(text="failure.colour == Colour.BLUE")
    assert search.find_example(conditions=[plans[Plan.SLOW], drawer]) is None
    assert search.find_example(conditions=[plans[Plan.SLOW], blue]) is None
    assert search.find_example(conditions=[plans[Plan.SQUEEZE], blue]) is not None
    both = [plans[Plan.SLOW], plans[Plan.SQUEEZE]]
    assert search.find_example(conditions=both) is None


# %% entries


def test_situation_needs_every_part():
    situation = Situation(
        kind=ObjectKind.CUP,
        ending=Ending.SLID_OUT,
        colours=(Colour.RED,),
        limits=(Limit(attribute_name="load_after_lift", is_above=False, bound=1.0),),
    )
    assert situation.holds_for(failure=make_failure(load_after_lift=0.5))
    assert not situation.holds_for(failure=make_failure(load_after_lift=1.0))
    assert not situation.holds_for(failure=make_failure())
    assert not situation.holds_for(
        failure=make_failure(load_after_lift=0.5, colour=Colour.BLUE)
    )


def test_entries_contradict_only_where_both_can_apply():
    def make_entry(*, bound: float, is_above: bool, plan: Plan) -> Entry:
        limit = Limit(attribute_name="fingers_off", is_above=is_above, bound=bound)
        return Entry(
            number=1,
            situation=Situation(
                kind=ObjectKind.CUP, ending=Ending.SLID_OUT, limits=(limit,)
            ),
            plan=plan,
            entry_class=EntryClass.TRUE,
        )

    below_five = make_entry(bound=5.0, is_above=False, plan=Plan.SLOW)
    above_three = make_entry(bound=3.0, is_above=True, plan=Plan.LOOK_CLOSER)
    above_five = make_entry(bound=5.0, is_above=True, plan=Plan.LOOK_CLOSER)
    assert below_five.contradicts(other=above_three)
    assert not below_five.contradicts(other=above_five)
    assert not above_three.contradicts(other=above_five)


def test_demand_is_broken_by_an_entry_that_leaves_out_the_colour():
    demand = Demand(strong_cup_colours=(Colour.RED,))

    def make_entry(*, colours: tuple[Colour, ...], kind: ObjectKind) -> Entry:
        return Entry(
            number=1,
            situation=Situation(kind=kind, ending=Ending.SLID_OUT, colours=colours),
            plan=Plan.SQUEEZE_AND_SLOW,
            entry_class=EntryClass.TRUE,
        )

    assert demand.is_broken_by(entry=make_entry(colours=(), kind=ObjectKind.CUP))
    assert not demand.is_broken_by(
        entry=make_entry(colours=(Colour.RED,), kind=ObjectKind.CUP)
    )
    assert not demand.is_broken_by(entry=make_entry(colours=(), kind=ObjectKind.DRAWER))


def test_lot_survives_being_stored():
    limit = Limit(attribute_name="fingers_off", is_above=True, bound=3.0)
    lot = Lot(
        workshop=1,
        after=300,
        lot_number=2,
        demand=Demand(strong_cup_colours=(Colour.RED, Colour.GREY)),
        entries=[
            Entry(
                number=1,
                situation=Situation(
                    kind=ObjectKind.CUP,
                    ending=Ending.SLID_OUT,
                    colours=(Colour.RED,),
                    limits=(limit,),
                ),
                plan=Plan.SLOW,
                entry_class=EntryClass.TRUE,
            )
        ],
    )
    assert Lot.from_json(data=lot.to_json()) == lot


# %% the checker and the rule engine agree


@pytest.mark.parametrize(
    "text",
    [
        "or_(case_variable.fingers_off > 3, not_(case_variable.load_after_lift <= 2))",
        "not_(and_(case_variable.colour == Colour.RED, case_variable.load_after_lift != None))",
        "and_(case_variable.load_after_lift != 2, not_(case_variable.colour != Colour.BLUE))",
        "not_(or_(case_variable.load_after_lift != 2, case_variable.fingers_off >= 3))",
    ],
)
def test_checker_agrees_with_the_rule_engine(text):
    case_variable = variable(Failure, domain=[])
    guard = GuardCondition(
        original_expression=ConditionParser(
            case_variable=case_variable,
            vocabulary=CaseVocabulary.from_case_type(
                case_type=Failure, withheld_attribute_names=["plan"]
            ),
        ).parse(text=text)
    )
    condition = ConditionReader(
        failure_name="case_variable", missing_differs=False
    ).read(node=ast.parse(text, mode="eval").body)
    for colour, fingers_off, load_after_lift in itertools.product(
        (Colour.RED, Colour.BLUE), (1.0, 3.0, 4.0), (None, 1.0, 2.0, 3.0)
    ):
        exactly_this = read(
            text=f"failure.kind == ObjectKind.CUP and failure.ending == Ending.SLID_OUT "
            f"and failure.colour == Colour.{colour.name} "
            f"and failure.fingers_off == {fingers_off} "
            f"and failure.load_after_lift == {load_after_lift}"
        )
        found = PossibleFailures().find_example(conditions=[condition, exactly_this])
        failure = make_failure(
            colour=colour, fingers_off=fingers_off, load_after_lift=load_after_lift
        )
        assert (found is not None) == guard.holds_for(
            shared_variable=case_variable, case=failure
        )


# %% rules and Python that a language model wrote


def apply_by_hand(*, rules: list[Rule], failure: Failure) -> tuple[Plan, str] | None:
    """
    :param rules: Rules in order.
    :param failure: A failure.
    :return: What they should say, worked out without the rule engine.
    """
    for rule in rules:
        holds = eval(
            rule.condition,
            {
                "case_variable": failure,
                "Colour": Colour,
                "and_": lambda *parts: all(parts),
                "or_": lambda *parts: any(parts),
            },
        )
        if holds:
            return apply_by_hand(rules=rule.exceptions, failure=failure) or (
                rule.plan,
                rule.name,
            )
    return None


def test_rule_engine_follows_order_and_exceptions():
    def make_rule(name: str, condition: str, plan: str, *exceptions: Rule) -> Rule:
        return Rule(
            name=name,
            condition=condition,
            plan=Plan[plan],
            exceptions=list(exceptions),
        )

    rules = [
        make_rule(
            "first",
            "case_variable.fingers_off > 2",
            "RECALIBRATE",
            make_rule(
                "red",
                "case_variable.colour == Colour.RED",
                "SLOW",
                make_rule("red far", "case_variable.cameras_apart > 8", "LOOK_CLOSER"),
            ),
            make_rule("very far", "case_variable.fingers_off > 4", "CALL_A_PERSON"),
            make_rule("far", "case_variable.cameras_apart > 8", "CHECK_PLACE"),
        ),
        make_rule(
            "second",
            "or_(case_variable.cameras_apart > 8, case_variable.colour == Colour.RED)",
            "SQUEEZE",
        ),
        make_rule("third", "case_variable.fingers_off > 1", "SAME_AGAIN"),
    ]
    tree = RuleTree(rules=rules)
    readable = {rule.name: rule.read() for rule in rules}
    for colour, fingers_off, cameras_apart in itertools.product(
        (Colour.RED, Colour.BLUE), (0.5, 1.5, 3.0, 5.0), (2.0, 9.0)
    ):
        failure = make_failure(
            colour=colour, fingers_off=fingers_off, cameras_apart=cameras_apart
        )
        found = tree.ask(failure=failure)
        assert (found and (found.plan, found.source)) == apply_by_hand(
            rules=rules, failure=failure
        )
        exactly_this = read(
            text=f"failure.colour == Colour.{colour.name} "
            f"and failure.fingers_off == {fingers_off} "
            f"and failure.cameras_apart == {cameras_apart}"
        )
        alone = RuleTree(rules=rules[:1]).ask(failure=failure)
        assert {
            plan
            for plan, condition in readable["first"].items()
            if PossibleFailures().find_example(conditions=[condition, exactly_this])
        } == ({alone.plan} if alone else set())


def test_rule_with_an_unknown_attribute_is_refused():
    rule = Rule(name="odd", condition="case_variable.weight > 2", plan=Plan.SLOW)
    with pytest.raises(UnusableKnowledgeError):
        RuleTree(rules=[rule]).ask(failure=make_failure())


@pytest.mark.parametrize(
    "text",
    [
        "import os",
        "def entry_1(failure):\n    return failure.__class__",
        "def entry_1(failure)",
        "def entry_1(failure):\n    return failure.load_after_lift > 1",
        "def entry_1(failure):\n    return open('x')",
        "def entry_2(failure):\n    return None",
    ],
)
def test_python_that_does_more_or_breaks_off_is_refused(text):
    with pytest.raises(UnusableKnowledgeError):
        PythonSource(text=text).call(name="entry_1", failure=make_failure())


# %% the program alone, with entries that were translated without a mistake


def translate(*, lot: Lot) -> RuleKnowledge:
    """
    :param lot: Some entries.
    :return: The same entries as rules, made without a language model.
    """

    def write(*, situation: Situation) -> str:
        """
        :param situation: A situation.
        :return: The situation as a condition.
        """
        parts = [
            f"case_variable.kind == ObjectKind.{situation.kind.name}",
            f"case_variable.ending == Ending.{situation.ending.name}",
            *(
                f"case_variable.{limit.attribute_name} "
                f"{'>' if limit.is_above else '<'} {limit.bound}"
                for limit in situation.limits
            ),
        ]
        colours = [
            f"case_variable.colour == Colour.{colour.name}"
            for colour in situation.colours
        ]
        if colours:
            parts.append(f"or_({', '.join(colours)})" if colours[1:] else colours[0])
        return f"and_({', '.join(parts)})"

    return RuleKnowledge(
        lot=lot,
        saved_rules=[],
        entry_rules=[
            Rule(
                name=entry.name,
                condition=write(situation=entry.situation),
                plan=entry.plan,
            )
            for entry in lot.entries
        ],
    )


@pytest.mark.parametrize("lot_number", [101, 102])
def test_program_alone_finds_what_was_planted(lot_number):
    lot = Lot.from_json(
        data=json.loads(find_lot_path(workshop=1, lot_number=lot_number).read_text())
    )
    saved = SavedKnowledge.load(workshop=1, after=300)
    knowledge = translate(lot=lot)
    reports = EntryChecker(knowledge=knowledge, episodes=saved.episodes).check()
    for entry, report in zip(lot.entries, reports):
        for episode in saved.episodes:
            advised = knowledge.ask_entry(name=entry.name, failure=episode.failure)
            assert (advised is entry.plan) == entry.situation.holds_for(
                failure=episode.failure
            )
        finding = report.verdict.finding
        match entry.entry_class:
            case EntryClass.NEVER_APPLIES:
                assert finding is Finding.NEVER_APPLIES
            case EntryClass.BREAKS_DEMAND:
                assert finding is Finding.BREAKS_DEMAND
            case EntryClass.CONTRADICTED_TRUE | EntryClass.CONTRADICTED_FALSE:
                assert finding is Finding.CONTRADICTS
                assert report.partners == [lot.find_partner(entry=entry).name]
            case EntryClass.FALSE | EntryClass.OUTDATED:
                assert finding in (Finding.FALSE, Finding.OUTDATED)
            case EntryClass.TRUE:
                assert finding in (Finding.NONE, Finding.FALSE, Finding.OUTDATED)


# %% questions, answered by the program from entries translated without a mistake


@pytest.mark.parametrize("workshop, lot_number", [(1, 101), (1, 102), (3, 2)])
def test_program_answers_every_question_about_the_entries_rightly(workshop, lot_number):
    path = find_lot_path(workshop=workshop, lot_number=lot_number)
    lot = Lot.from_json(data=json.loads(path.read_text()))
    saved = SavedKnowledge.load(workshop=workshop, after=300)
    maker = QuestionMaker(
        lot=lot,
        exam=[
            stored.failure
            for stored in saved.stored
            if stored.is_exam and stored.failure.number >= 200
        ],
    )
    questions = maker.draw()
    answerer = ProgramAnswerer(
        checker=EntryChecker(knowledge=translate(lot=lot), episodes=saved.episodes),
        new_failures=maker.new_failures,
    )
    for question in questions:
        if question.question_class is not QuestionClass.DECIDES:
            assert answerer.answer(question=question) == list(question.truth)


def test_situation_within_another():
    def make_situation(*, colours: tuple[Colour, ...], bound: float) -> Situation:
        limit = Limit(attribute_name="fingers_off", is_above=True, bound=bound)
        return Situation(
            kind=ObjectKind.CUP,
            ending=Ending.SLID_OUT,
            colours=colours,
            limits=(limit,),
        )

    narrow = make_situation(colours=(Colour.RED,), bound=4.0)
    wide = make_situation(colours=(), bound=3.0)
    assert narrow.is_within(other=wide)
    assert not wide.is_within(other=narrow)
    assert not make_situation(colours=(), bound=5.0).is_within(other=narrow)


# %% all of the knowledge taken apart


PYTHON_WITH_HELPERS = """
STRONG = (Colour.RED, Colour.ORANGE)

def over(value, limit=9.0):
    return value is not None and value > limit

def is_strong(failure):
    # reads a name from outside
    return failure.colour in STRONG

def decide_cup(failure):
    far = over(failure.fingers_off)
    load = failure.load_after_lift
    if far and is_strong(failure):
        return ("SQUEEZE", "strong") if over(load, limit=2) else ("SLOW", "strong")
    far = load is None
    if far:
        return ("RECALIBRATE", "no load")
    return ("LOOK_CLOSER", "the rest")

def decide(failure):
    if failure.kind == ObjectKind.CUP:
        return decide_cup(failure)
    return ("CALL_A_PERSON", "a drawer")
"""


def test_python_with_helpers_is_read_as_it_runs():
    source = PythonSource(text=PYTHON_WITH_HELPERS)
    plans = source.read_plans(name="decide")
    for kind, colour, fingers_off, load in itertools.product(
        ObjectKind, (Colour.RED, Colour.GREY), (1.0, 9.0, 12.0), (None, 1.0, 3.0)
    ):
        failure = make_failure(
            kind=kind, colour=colour, fingers_off=fingers_off, load_after_lift=load
        )
        told = {
            plan.name
            for plan, condition in plans.items()
            if condition.holds_for(failure=failure)
        }
        assert told == {source.call(name="decide", failure=failure)[0]}


def test_python_with_a_loop_is_not_read():
    text = "def decide(failure):\n    for one in (1, 2):\n        return ('SLOW', '')"
    with pytest.raises(NotReadableError):
        PythonSource(text=text).read_plans(name="decide")


def test_whole_knowledge_is_shown_to_keep_the_demand_only_without_what_breaks_it():
    lot = Lot.from_json(
        data=json.loads(find_lot_path(workshop=1, lot_number=101).read_text())
    )
    saved = SavedKnowledge.load(workshop=1, after=300)
    checker = EntryChecker(knowledge=translate(lot=lot), episodes=saved.episodes)
    failures = [stored.failure for stored in saved.stored[:60]]
    breaking = frozenset(
        entry.name
        for entry in lot.entries
        if entry.entry_class is EntryClass.BREAKS_DEMAND
    )
    before = checker.check_everything(struck=frozenset(), failures=failures)
    after = checker.check_everything(struck=breaking, failures=failures)
    assert not before.is_shown_to_keep_the_demand
    assert after.is_shown_to_keep_the_demand
    assert before.failures_told_rightly == after.failures_told_rightly == 60
