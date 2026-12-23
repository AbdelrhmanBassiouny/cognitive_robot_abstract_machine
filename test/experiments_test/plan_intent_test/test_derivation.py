"""
Tests of what follows from a run of a plan with a step and one without it.
"""

from __future__ import annotations

from dataclasses import replace
from math import radians

import numpy as np
import pytest

from experiments.plan_intent.cases import BetweenStacks
from experiments.plan_intent.derivation import RunComparison
from experiments.plan_intent.purposes import (
    BringsToPlace,
    KeepsClear,
    KeepsUpright,
    MakesPossible,
    PlanStep,
    Purpose,
)
from experiments.plan_intent.watched_run import HeldDuring, RunRecord, Touch

# %% fixtures


@pytest.fixture(scope="module")
def comparison() -> RunComparison:
    """
    A comparison of two runs in which nothing differs yet.
    """
    case = BetweenStacks()
    scene = case.create_scene()
    plan = case.build_plan(scene=scene, left_out=None)
    record = RunRecord(
        largest_tilts={HeldDuring(position=2, held="milk"): 0.1},
        final_positions={"milk": np.zeros(3)},
    )
    return RunComparison(
        steps=[
            PlanStep(position=position, node=node)
            for position, node in enumerate(plan.nodes)
        ],
        scene=scene,
        with_step=record,
        without_step=record,
    )


def purposes_without_turn(
    *, comparison: RunComparison, without_step: RunRecord
) -> list[Purpose]:
    """
    :param comparison: The comparison holding the full run.
    :param without_step: What happened without the turn, the step at position 1.
    :return: What the turn is there for.
    """
    return replace(comparison, without_step=without_step).purposes_of(
        step=comparison.steps[1]
    )


# %% what follows from a difference


def test_equal_runs_give_no_purpose(comparison: RunComparison) -> None:
    assert comparison.purposes_of(step=comparison.steps[1]) == []


def test_added_touch_is_given_once_at_its_first_later_step(
    comparison: RunComparison,
) -> None:
    without_step = replace(
        comparison.without_step,
        touches={
            Touch(position=position, moving="milk", obstacle="neighbour")
            for position in (0, 2, 3)
        },
    )
    world = comparison.scene.world
    assert purposes_without_turn(comparison=comparison, without_step=without_step) == [
        KeepsClear(
            step=comparison.steps[1],
            later_step=comparison.steps[2],
            moving=world.get_body_by_name(name="milk"),
            obstacle=world.get_body_by_name(name="neighbour"),
        )
    ]


def test_touch_of_the_full_plan_is_no_purpose(comparison: RunComparison) -> None:
    touching = replace(
        comparison.without_step,
        touches={Touch(position=2, moving="milk", obstacle="neighbour")},
    )
    same_touch = replace(comparison, with_step=touching, without_step=touching)
    assert same_touch.purposes_of(step=comparison.steps[1]) == []


@pytest.mark.parametrize("added_degrees, purposes", [(14, 0), (16, 1)])
def test_only_a_clear_tilt_counts(
    comparison: RunComparison, added_degrees: int, purposes: int
) -> None:
    without_step = replace(
        comparison.without_step,
        largest_tilts={
            HeldDuring(position=2, held="milk"): 0.1 + radians(added_degrees)
        },
    )
    found = purposes_without_turn(comparison=comparison, without_step=without_step)
    assert [type(purpose) for purpose in found] == [KeepsUpright] * purposes


def test_unfinished_step_is_what_the_step_makes_possible(
    comparison: RunComparison,
) -> None:
    without_step = replace(
        comparison.without_step,
        unfinished_position=3,
        final_positions={"milk": np.ones(3)},
    )
    assert purposes_without_turn(comparison=comparison, without_step=without_step) == [
        MakesPossible(step=comparison.steps[1], later_step=comparison.steps[3])
    ]


def test_object_ending_elsewhere_is_brought_by_the_step(
    comparison: RunComparison,
) -> None:
    without_step = replace(
        comparison.without_step, final_positions={"milk": np.array([0.0, 0.0, 2.0])}
    )
    assert purposes_without_turn(comparison=comparison, without_step=without_step) == [
        BringsToPlace(
            step=comparison.steps[1],
            brought=comparison.scene.world.get_body_by_name(name="milk"),
            distance=2.0,
        )
    ]
