"""
Tests of the check that ends lowering the tool: whether the bodies came to touch, and
that a plan holding the check is stored with its run.
"""

from __future__ import annotations

import pytest

from coraplex.plans.context_extensions import RobotAccess
from cramph.context import StatechartContext
from cramph.data_types import LifeCycleValue
from cramph.executor import StatechartExecutor
from cramph.node import StatechartNode
from cramph.statechart import Statechart
from experiments.robocasa_atomic_tasks.exceptions import NothingTouched
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron
from experiments.robocasa_atomic_tasks.skills import (
    LowerTheToolUntilTouchingAction,
    TouchCheckAfterLowering,
)

from ...statechart_json_round_trip import StatechartSentThroughJSON
from .test_bodies_touch import block_above_a_base

# %% storing a plan that lowers the tool


@pytest.fixture
def plan_lowering_the_tool(panda_omron: PandaOmron) -> Statechart:
    """
    :return: A plan lowering the PandaOmron's tool until its gripper touches its base,
        with the steps the action is made of.
    """
    [arm] = panda_omron.all_arms
    statechart = Statechart(
        context=StatechartContext.with_extensions(
            world=panda_omron._world, extensions=[RobotAccess(robot=panda_omron)]
        )
    )
    statechart.add_node(
        node=LowerTheToolUntilTouchingAction(
            arm=arm,
            bodies=list(arm.end_effector.bodies_with_collision),
            others=[panda_omron.root],
        )
    )
    return statechart


def test_a_plan_lowering_the_tool_until_touching_survives_its_json(
    plan_lowering_the_tool: Statechart,
):
    sent = StatechartSentThroughJSON.received_in(
        sent=plan_lowering_the_tool, context=plan_lowering_the_tool.context
    )

    assert sent.write_received_document() == sent.sent_document


# %% checking that the bodies touch


def check_the_block_touches_the_base(*, gap: float) -> StatechartNode:
    """
    :param gap: How far above the base's top the block's underside lies, in metres;
        negative where it is pressed into the base.
    :return: The check that the block touches the base, after the plan holding it ran.
    """
    scene = block_above_a_base(gap)
    check = TouchCheckAfterLowering(
        bodies=[scene.block], others=[scene.base], distance=0.25
    )
    executor = StatechartExecutor(context=StatechartContext(world=scene.world))
    statechart = Statechart(context=executor.context)
    statechart.add_node(node=check)
    executor.compile(statechart=statechart)
    for _ in range(2):
        executor.tick()
    return check


def test_the_check_succeeds_where_the_bodies_touch():
    check = check_the_block_touches_the_base(gap=-0.001)

    assert check.life_cycle_state == LifeCycleValue.SUCCEEDED


def test_the_check_raises_where_nothing_touches():
    with pytest.raises(NothingTouched):
        check_the_block_touches_the_base(gap=0.05)
