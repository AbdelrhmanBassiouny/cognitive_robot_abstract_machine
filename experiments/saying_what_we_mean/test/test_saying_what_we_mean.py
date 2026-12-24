"""
Tests of the parts that need neither the simulator nor a language model.

Run from the folder above: python -m pytest test
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from checks import PythonCheck
from hidden_changes import AddedDemand, ChangeKind, every_change
from overlap import made_alike
from reachable import KnowingJudge, PossiblePerson
from recipes import Kind, Put, SetOpening, Support, all_recipes
from score import Rate, score_condition
from situation import Place, Situation, TaskStates, Thing

# %% fixtures


def make_thing(
    *, name: str, tilt: float = 0.0, touching: tuple[str, ...] = ("table",)
) -> Thing:
    """
    :param name: The thing's name.
    :param tilt: How far it is tipped.
    :param touching: What it touches.
    :return: A thing at the origin.
    """
    return Thing(
        name=name,
        x=0.0,
        y=0.0,
        height_above_floor=0.9,
        radius=0.1,
        tilt=tilt,
        touching=list(touching),
        inside=[],
        gap_to={},
        centre_distance_to={},
        moved=0.0,
    )


def make_situation(*things: Thing) -> Situation:
    """
    :param things: The things in it.
    :return: A kitchen with one door.
    """
    return Situation(
        things=list(things), places=[Place(name="cabinet", openings={"door": 0.0})]
    )


@pytest.fixture(scope="module")
def saved_tasks() -> list[TaskStates]:
    """
    :return: The end states this folder holds.
    """
    folder = Path(__file__).parents[1] / "results" / "states"
    return [TaskStates.load(path) for path in sorted(folder.glob("*.json"))]


# %% situations


def test_situation_survives_json():
    situation = make_situation(make_thing(name="cup"))
    assert Situation.from_json(situation.to_json()).to_json() == situation.to_json()


@pytest.mark.parametrize(
    ("thing", "count"),
    [
        (make_thing(name="cup"), 0),
        (make_thing(name="cup", tilt=175.0), 1),
        (make_thing(name="sponge", tilt=175.0), 0),
        (make_thing(name="cup", touching=("floor",)), 1),
    ],
)
def test_mishaps_are_dishes_upside_down_and_things_on_the_floor(
    thing: Thing, count: int
):
    assert len(make_situation(thing).mishaps()) == count


# %% recipes


def test_every_recipe_has_a_start_and_a_done_state():
    for recipe in all_recipes():
        kinds = [variation.kind for variation in recipe.variations()]
        assert kinds.count(Kind.START) == 1
        assert Kind.DONE in kinds


def test_skipping_a_step_leaves_only_that_step_out():
    recipe = next(
        recipe for recipe in all_recipes() if recipe.task == "StackBowlsInSink"
    )
    variations = {variation.name: variation for variation in recipe.variations()}
    assert variations["all but moving receptacle1"].steps == recipe.steps[1:]


def test_dropping_a_thing_puts_it_on_the_floor():
    recipe = next(
        recipe for recipe in all_recipes() if recipe.task == "StackBowlsInSink"
    )
    variations = {variation.name: variation for variation in recipe.variations()}
    dropped = variations["receptacle1 dropped on the floor"].steps[0]
    assert isinstance(dropped, Put)
    assert dropped.onto == Support.FLOOR


def test_a_door_is_also_left_open_a_little_and_a_lot():
    recipe = next(recipe for recipe in all_recipes() if recipe.task == "CandleCleanup")
    openings = {
        step.opening
        for variation in recipe.variations()
        for step in variation.steps
        if isinstance(step, SetOpening)
    }
    assert openings == {0.0, 0.03, 0.4, 0.8}


# %% saved end states


def test_each_task_has_accepted_and_refused_end_states(saved_tasks: list[TaskStates]):
    assert len(saved_tasks) == len(all_recipes())
    for task in saved_tasks:
        assert {state.accepted for state in task.end_states} == {True, False}


def test_the_untouched_kitchen_is_never_accepted(saved_tasks: list[TaskStates]):
    for task in saved_tasks:
        [start] = [state for state in task.end_states if state.kind == Kind.START]
        assert not start.accepted


# %% checks written by a model


def decide(code: str, *, situation: Situation) -> list[bool | None]:
    """
    :param code: The body of a reply.
    :param situation: The kitchen, before and after.
    :return: What the check in it says.
    """
    return PythonCheck.from_answer(f"```python\n{code}\n```").decide(
        start=situation, ends=[situation]
    )


def test_a_check_decides():
    code = "def is_done(start, end):\n    return end.thing('cup').tilt < 10"
    assert decide(code, situation=make_situation(make_thing(name="cup"))) == [True]
    assert decide(
        code, situation=make_situation(make_thing(name="cup", tilt=90.0))
    ) == [False]


def test_a_check_cannot_reach_files():
    code = "import os\ndef is_done(start, end):\n    return True"
    assert decide(code, situation=make_situation(make_thing(name="cup"))) == [None]


def test_a_reply_without_code_gives_no_verdict():
    check = PythonCheck.from_answer("I am not sure.")
    situation = make_situation(make_thing(name="cup"))
    assert check.decide(start=situation, ends=[situation]) == [None]


# %% scores


def test_every_task_counts_alike():
    rate = Rate.over_tasks({"many": [True] * 9 + [False], "few": [False]})
    assert rate.value == pytest.approx(0.45)
    assert rate.tasks == 2


def test_mishaps_are_kept_apart():
    decision = {
        "task": "t",
        "repeat": 0,
        "mishaps": [],
        "accepted": True,
        "verdict": True,
    }
    row = score_condition(
        {}, [decision, decision | {"accepted": False}, decision | {"mishaps": ["cup"]}]
    )
    assert row.wrongly_accepted.value == 1.0
    assert row.wrongly_rejected.value == 0.0
    assert row.accepted_mishaps.value == 1.0


# %% changed checks


CHECK = """\
    def _check_success(self):
        close = self.distance("cup") < 0.4
        shut = self.door[0:1].is_shut(rack=-1)
        gripper_far = self.gripper_far("cup")
        return close and shut and gripper_far
"""


def test_a_change_halves_or_doubles_only_real_limits():
    numbers = [
        change for change in every_change(CHECK) if change.kind is ChangeKind.NUMBER
    ]
    assert [change.words for change in numbers] == [
        "line 2: 0.2 instead of 0.4",
        "line 2: 0.8 instead of 0.4",
    ]


def test_every_part_but_the_gripper_can_be_dropped():
    dropped = [
        change for change in every_change(CHECK) if change.kind is ChangeKind.DROPPED
    ]
    assert [change.words for change in dropped] == [
        "does not matter: close",
        "does not matter: shut",
    ]


def test_an_added_demand_is_part_of_the_changed_check():
    [change] = [
        change for change in every_change(CHECK) if change.added is AddedDemand.ALL_SHUT
    ]
    assert AddedDemand.ALL_SHUT in change.describe()
    assert change.added.is_met(situation=make_situation(), moved=frozenset())


def test_another_kitchen_is_told_from_the_recorded_one():
    situation = make_situation(make_thing(name="cup"))
    other = make_situation(make_thing(name="cup"))
    assert situation.is_close_to(other)
    other.things[0].x = 0.1
    assert not situation.is_close_to(other)
    assert not situation.is_close_to(make_situation(make_thing(name="mug")))


# %% what the answers allow


@pytest.fixture
def knowing_judge() -> KnowingJudge:
    """
    :return: A judge who knows two possible people that want opposite things.
    """
    people = [
        PossiblePerson(
            kind=ChangeKind.NUMBER,
            words=words,
            scored={"near": wants_near, "far": not wants_near},
            practice={"near": wants_near},
        )
        for words, wants_near in (("near", True), ("far", False))
    ]
    return KnowingJudge(people=people, mishaps=frozenset())


def test_an_answer_rules_out_who_would_have_said_something_else(
    knowing_judge: KnowingJudge,
):
    assert knowing_judge.chances(heard={}) == [0.5, 0.5]
    assert knowing_judge.chances(heard={"near": False}) == [0.0, 1.0]


def test_the_knowing_judge_decides_as_the_person_left_over(knowing_judge: KnowingJudge):
    counted = frozenset({"near", "far"})
    for person in knowing_judge.people:
        decided = knowing_judge.decide(heard=person.practice, counted=counted)
        assert decided == person.scored


def test_end_states_made_by_the_same_steps_are_left_out_together():
    recipe = all_recipes()[0]
    [first, again] = [
        variation.name
        for variation in recipe.variations()
        if variation.steps == recipe.steps
    ]
    assert made_alike({first}) == made_alike({again}) == {first, again}
    assert made_alike({"nothing"}) == {"nothing"}


# %% the smallest planner


def test_a_plan_reaches_its_goal_by_allowed_steps():
    pytest.importorskip("krrood.planning")
    from krrood.entity_query_language.factories import literal

    from smallest_planner import (
        BreadthFirstPlanner,
        Cabinet,
        CloseDoor,
        Hand,
        Item,
        OpenDoor,
    )
    from smallest_planner import PickUp, PutDown, Spot

    hand = Hand(name="hand")
    table, cabinet = Spot(name="table"), Cabinet(name="cabinet", reachable=False)
    cup = Item(name="cup", spot=table)
    planner = BreadthFirstPlanner(actions=[PickUp, PutDown, OpenDoor, CloseDoor])
    plan = planner.find_plan(goal=literal(cup).spot == cabinet)
    assert [type(step) for step in plan] == [OpenDoor, PickUp, PutDown]
    assert hand is not None
