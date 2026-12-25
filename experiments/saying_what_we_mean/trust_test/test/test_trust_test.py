"""
Tests of the trust test that need neither a solver nor a language model.

PYTHONPATH=. python -m pytest --confcutdir=. trust_test/test
"""

from __future__ import annotations

import random
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parents[1]),
    str(HERE.parents[1] / "second_check"),
    str(HERE.parent),
]

import krrood.ontomatic  # noqa: E402, F401  (EQL does not load without it)
from conditions import (  # noqa: E402
    Amount,
    AmountCompares,
    Comparison,
    Every,
    Fact,
    FactHolds,
    Opposite,
    Relation,
)
from edited_kitchen import EditedKitchen  # noqa: E402
from laws import KitchenLaws, number  # noqa: E402
from situation import Place, Situation, Thing  # noqa: E402
from small_world import SmallWorld  # noqa: E402
from solver import QuestionWriter  # noqa: E402
from step_into_python import (  # noqa: E402
    RunWasStopped,
    SteppedRun,
    requirements_in,
)
from trust_questions import TriedGoal  # noqa: E402
from two_notations import GoalText, HasNoCounterpart  # noqa: E402
from ways_to_answer import requirements_of  # noqa: E402
from written import ExistingGoal  # noqa: E402
from written_goals import Language  # noqa: E402

# %% a small kitchen and its goals


@pytest.fixture
def start() -> Situation:
    """
    :return: A kitchen with a cup and a plate on a table and a cabinet that is shut.
    """
    things = [
        Thing(
            name=name,
            x=0.0,
            y=0.0,
            height_above_floor=0.9,
            radius=0.1,
            tilt=0.0,
            touching=["table"],
            inside=[],
            gap_to={other: 0.25, "cabinet": 1.0, "table": 0.0},
            centre_distance_to={other: 0.4},
            moved=0.0,
        )
        for name, other in (("cup", "plate"), ("plate", "cup"))
    ]
    places = [
        Place(name="cabinet", openings={"door": 0.0}),
        Place(name="table", openings={}),
    ]
    return Situation(things=things, places=places)


@pytest.fixture
def laws(start: Situation) -> KitchenLaws:
    """
    :param start: The kitchen.
    :return: Its laws.
    """
    return KitchenLaws(start=start)


def goal_named(*, name: str, language: Language) -> ExistingGoal:
    """
    :param name: The name of a goal in the test files.
    :param language: Its language.
    :return: That goal.
    """
    text = (HERE / f"{language.lower()}_goals.md").read_text()
    code = re.search(r"```python\n(.*?)```", text, flags=re.DOTALL)[1]
    return ExistingGoal(
        language=language, task="Tidy", written_by="a test", name=name, code=code
    )


@pytest.fixture
def tilt() -> Fact:
    """
    :return: How far the cup is tipped.
    """
    return Fact(relation=Relation.TILT, subject="cup")


READABLE = [
    (Language.PYTHON, "goal_tidy"),
    (Language.PYTHON, "goal_airing"),
    (Language.PYTHON, "goal_within_reach"),
    (Language.PYTHON, "goal_any_upright"),
    (Language.PYTHON, "goal_of_a_doorless_place"),
    (Language.EQL, "goal_tidy"),
    (Language.EQL, "goal_dry"),
    (Language.EQL, "goal_one_of_two"),
]

# %% reading goals


@pytest.mark.parametrize(("language", "name"), READABLE)
def test_what_is_read_decides_every_kitchen_as_the_goal_does(
    language: Language, name: str, start: Situation, laws: KitchenLaws
) -> None:
    goal = goal_named(name=name, language=language)
    condition = goal.read(start=start)
    world = SmallWorld(conditions=[condition], laws=laws, kitchen=start)
    kitchens = [world.kitchen_with(values=values) for values in world.possible_values()]
    verdicts = [goal.holds_in(situation=kitchen) for kitchen in kitchens]
    assert verdicts == [condition.holds_in(situation=kitchen) for kitchen in kitchens]
    assert set(verdicts) == {True, False}


def test_both_languages_are_read_into_the_same_form(start: Situation) -> None:
    conditions = [
        goal_named(name="goal_tidy", language=language).read(start=start)
        for language in Language
    ]
    assert conditions[0].facts() == conditions[1].facts()
    assert [requirements_of(condition=condition) for condition in conditions][
        0
    ] == requirements_of(condition=conditions[1])


def test_a_goal_about_coordinates_is_not_read(start: Situation) -> None:
    with pytest.raises(AttributeError):
        goal_named(name="goal_by_place", language=Language.PYTHON).read(start=start)


# %% the laws


def test_a_pair_has_one_spelling_whichever_thing_comes_first(laws: KitchenLaws) -> None:
    one = Fact(relation=Relation.GAP, subject="cup", other="plate")
    other = Fact(relation=Relation.GAP, subject="plate", other="cup")
    assert laws.same_fact(fact=one) == laws.same_fact(fact=other)


def test_a_thing_is_not_in_two_places_at_once(laws: KitchenLaws) -> None:
    here = Fact(relation=Relation.IS_INSIDE, subject="cup", other="cabinet")
    there = Fact(relation=Relation.IS_INSIDE, subject="cup", other="drawer")
    broken = [
        law
        for law in laws.about(facts={here, there})
        if not law.holds_with(answer={here: True, there: True}.__getitem__)
    ]
    assert broken
    for law in laws.about(facts={here, there}):
        assert law.holds_with(answer={here: True, there: False}.__getitem__)


# %% editing a kitchen


def test_editing_a_pair_changes_both_things_and_not_the_original(
    start: Situation,
) -> None:
    edited = EditedKitchen.copy_of(situation=start)
    touching = Fact(relation=Relation.IS_TOUCHING, subject="cup", other="plate")
    gap = Fact(relation=Relation.GAP, subject="cup", other="plate")
    edited.set_all(values={touching: True, gap: 0.01})
    assert "cup" in edited.situation.thing("plate").touching
    assert edited.situation.thing("plate").gap_to["cup"] == 0.01
    assert "plate" not in start.thing("cup").touching


# %% the small world


def test_a_place_without_doors_leaves_kitchens_to_try(
    start: Situation, laws: KitchenLaws
) -> None:
    goal = goal_named(name="goal_of_a_doorless_place", language=Language.PYTHON)
    world = SmallWorld(conditions=[goal.read(start=start)], laws=laws, kitchen=start)
    widest = Fact(relation=Relation.OPENING, subject="table")
    assert {values[widest] for values in world.possible_values()} == {0.0}


def test_a_comparison_of_two_measured_numbers_is_not_settled_by_trying(
    start: Situation, laws: KitchenLaws
) -> None:
    goal = goal_named(name="goal_two_distances", language=Language.PYTHON)
    world = SmallWorld(conditions=[goal.read(start=start)], laws=laws, kitchen=start)
    assert not world.is_complete


def test_limits_of_the_laws_are_tried_too(start: Situation, laws: KitchenLaws) -> None:
    on_floor = Fact(relation=Relation.IS_TOUCHING, subject="cup", other="floor")
    height = Fact(relation=Relation.HEIGHT, subject="cup")
    high = number(fact=height, comparison=Comparison.ABOVE, value=0.5)
    world = SmallWorld(
        conditions=[FactHolds(fact=on_floor), high], laws=laws, kitchen=start
    )
    found = list(world.possible_values())
    assert any(values[on_floor] for values in found)
    assert not any(values[on_floor] and values[height] > 0.5 for values in found)


def test_varied_numbers_stay_between_the_same_limits(
    start: Situation, laws: KitchenLaws, tilt: Fact
) -> None:
    upright = number(fact=tilt, comparison=Comparison.BELOW, value=30.0)
    world = SmallWorld(conditions=[upright], laws=laws, kitchen=start)
    chance = random.Random(1)
    for value in (15.0, 105.0):
        for _ in range(50):
            varied = world.varied(values={tilt: value}, chance=chance)
            assert (varied[tilt] < 30.0) is (value < 30.0)
            assert not world.is_at_a_limit(values=varied)


def test_only_the_facts_that_rule_a_goal_out_are_to_blame(
    start: Situation, laws: KitchenLaws, tilt: Fact
) -> None:
    height = Fact(relation=Relation.HEIGHT, subject="cup")
    moved = Fact(relation=Relation.MOVED, subject="cup")
    goal = Every(
        parts=(
            number(fact=tilt, comparison=Comparison.BELOW, value=30.0),
            number(fact=height, comparison=Comparison.ABOVE, value=0.5),
            number(fact=moved, comparison=Comparison.ABOVE, value=0.2),
        )
    )
    world = SmallWorld(conditions=[goal], laws=laws, kitchen=start)
    tried = TriedGoal(
        world=world,
        verdicts=[
            (values, goal.holds_with(answer=values.__getitem__))
            for values in world.possible_values()
        ],
    )
    failing = next(
        values
        for values, _ in tried.verdicts
        if values[tilt] > 30.0 and values[height] > 0.5 and values[moved] < 0.2
    )
    assert tried.to_blame(values=failing) == {tilt, moved}


# %% writing for the solver


def test_a_failed_comparison_is_written_with_its_law(
    laws: KitchenLaws, tilt: Fact
) -> None:
    writer = QuestionWriter(laws=laws)
    upright = AmountCompares(
        amount=Amount(constant=-30.0, shares=((tilt, 1.0),)),
        comparison=Comparison.BELOW,
    )
    text = writer.text_of(condition=Opposite(condition=upright))
    name = writer.names[tilt]
    assert text.startswith("(not (< ")
    assert name in text
    assert f"(declare-const {name} Real)" in writer.lines_about_facts()


def test_the_values_of_an_example_are_read_back(laws: KitchenLaws, tilt: Fact) -> None:
    height = Fact(relation=Relation.HEIGHT, subject="cup")
    writer = QuestionWriter(laws=laws)
    names = [writer.name_of(fact=fact) for fact in (tilt, height)]
    text = f"((true true) ({names[0]} (/ 3.0 5.0)) ({names[1]} (- (/ 1.0 100.0))))"
    assert writer.values_in(text=text) == {tilt: 0.6, height: -0.01}


# %% two notations


@pytest.mark.parametrize(
    ("language", "name"),
    [
        (Language.PYTHON, "goal_tidy"),
        (Language.PYTHON, "goal_any_upright"),
        (Language.EQL, "goal_tidy"),
        (Language.EQL, "goal_dry"),
    ],
)
def test_a_translated_goal_decides_every_kitchen_the_same(
    language: Language, name: str, start: Situation, laws: KitchenLaws
) -> None:
    goal = goal_named(name=name, language=language)
    text = GoalText.cut_out(
        language=language, code=goal.code, name=name, new_name="goal"
    )
    other = text.in_the_other_notation()
    assert other.language is not language
    translated = ExistingGoal(
        language=other.language, task="", written_by="", name="goal", code=other.code
    )
    world = SmallWorld(conditions=[goal.read(start=start)], laws=laws, kitchen=start)
    for values in world.possible_values():
        kitchen = world.kitchen_with(values=values)
        assert translated.holds_in(situation=kitchen) is goal.holds_in(
            situation=kitchen
        )


def test_a_goal_that_branches_has_no_counterpart() -> None:
    goal = goal_named(name="goal_within_reach", language=Language.PYTHON)
    text = GoalText.cut_out(
        language=goal.language, code=goal.code, name=goal.name, new_name="goal"
    )
    with pytest.raises(HasNoCounterpart):
        text.in_the_other_notation()


def test_a_cut_out_goal_keeps_its_helpers_and_loses_remarks() -> None:
    goal = goal_named(name="goal_airing", language=Language.PYTHON)
    airing = GoalText.cut_out(
        language=goal.language, code=goal.code, name=goal.name, new_name="goal_1"
    )
    tidy = GoalText.cut_out(
        language=goal.language, code=goal.code, name="goal_tidy", new_name="goal_2"
    )
    assert "#" not in airing.code
    assert "goal_2_shut" in tidy.code
    assert "airing" not in tidy.code


# %% stepping into Python


@pytest.fixture
def tidy_code() -> str:
    """
    :return: The Python goal that demands three things, on its own.
    """
    goal = goal_named(name="goal_tidy", language=Language.PYTHON)
    return GoalText.cut_out(
        language=goal.language, code=goal.code, name=goal.name, new_name="goal"
    ).code


def test_a_pretended_fact_leaves_the_kitchen_alone(
    tidy_code: str, start: Situation, laws: KitchenLaws
) -> None:
    inside = Fact(relation=Relation.IS_INSIDE, subject="cup", other="cabinet")
    plain = SteppedRun(code=tidy_code, kitchen=start, laws=laws)
    pretending = SteppedRun(
        code=tidy_code, kitchen=start, laws=laws, pretended={inside: True}
    )
    assert (plain.verdict(), pretending.verdict()) == (False, True)
    assert start.thing("cup").inside == []


def test_only_the_chosen_requirement_is_turned_round(
    tidy_code: str, start: Situation, laws: KitchenLaws
) -> None:
    assert len(requirements_in(code=tidy_code)) == 3
    verdicts = [
        SteppedRun(code=tidy_code, kitchen=start, laws=laws, turned=turned).verdict()
        for turned in range(3)
    ]
    assert verdicts == [True, False, False]


def test_a_stopped_run_asks_nothing_more(
    tidy_code: str, start: Situation, laws: KitchenLaws
) -> None:
    inside = Fact(relation=Relation.IS_INSIDE, subject="cup", other="cabinet")
    run = SteppedRun(
        code=tidy_code,
        kitchen=start,
        laws=laws,
        pretended={inside: True},
        stop_before=1,
    )
    with pytest.raises(RunWasStopped):
        run.verdict()
    assert run.asked == [inside]


# %% the prompts


def test_every_prepared_text_says_how_to_answer() -> None:
    prompts = HERE.parent / "prompts"
    for name in ("clash", "safety", "blame", "decide"):
        assert "ANSWER:" in (prompts / f"{name}.md").read_text()
