"""
Tests of the check that ends lowering the tool: whether the bodies came to touch, and
that a plan holding the check is stored with its run.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from coraplex.plans.context_extensions import RobotAccess
from cramph.composites import Parallel, Sequence
from cramph.context import StatechartContext
from cramph.data_types import LifeCycleValue, ObservationStateValue
from cramph.executor import StatechartExecutor
from cramph.monitors import CheckTickCount
from cramph.node import StatechartNode
from cramph.statechart import Statechart
from experiments.robocasa_atomic_tasks.exceptions import NothingTouched
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron
from experiments.robocasa_atomic_tasks.skills import (
    BodiesTouch,
    LowerTheToolUntilTouchingAction,
    TouchCheckAfterLowering,
)

from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)

from ...statechart_json_round_trip import StatechartSentThroughJSON
from .test_bodies_touch import BlockAboveABase, block_above_a_base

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


# %% a touch that ended the lowering


@dataclass(kw_only=True)
class LoweringWithoutARobot:
    """
    The steps of lowering until touching, with a block in place of the hand and a wait
    in place of the way down.
    """

    gap: float
    """
    How far above the base's top the block's underside lies at first, in metres.
    """

    touching: BodiesTouch = field(init=False)
    """
    The observation that ends the lowering where the block touches the base.
    """

    check: TouchCheckAfterLowering = field(init=False)
    """
    The check after the lowering.
    """

    scene: BlockAboveABase = field(init=False)
    """
    The block and the base.
    """

    executor: StatechartExecutor = field(init=False)
    """
    Runs the two steps.
    """

    def __post_init__(self) -> None:
        self.scene = block_above_a_base(self.gap)
        bodies, others = [self.scene.block], [self.scene.base]
        self.touching = BodiesTouch(bodies=bodies, others=others)
        self.check = TouchCheckAfterLowering(
            bodies=bodies,
            others=others,
            distance=0.25,
            touching_while_lowering=self.touching,
        )
        self.executor = StatechartExecutor(
            context=StatechartContext(world=self.scene.world)
        )
        statechart = Statechart(context=self.executor.context)
        way_down = CheckTickCount(threshold=5)
        statechart.add_node(
            node=Sequence(
                nodes=[
                    Parallel(nodes=[way_down, self.touching], minimum_success=1),
                    self.check,
                ]
            )
        )
        self.executor.compile(statechart=statechart)

    def tick_until_the_block_touches(self) -> None:
        """
        Run until the block was first observed to touch the base.
        """
        while self.touching.observation_state != ObservationStateValue.TRUE:
            self.executor.tick()

    def lift_the_block(self) -> None:
        """
        Put the block where it touches nothing.
        """
        self.scene.block.parent_connection.origin = (
            HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                z=0.5, reference_frame=self.scene.world.root
            )
        )


def test_a_touch_that_ended_the_lowering_counts_after_the_bodies_came_apart():
    lowering = LoweringWithoutARobot(gap=-0.001)
    lowering.tick_until_the_block_touches()
    lowering.lift_the_block()

    for _ in range(10):
        lowering.executor.tick()

    assert not lowering.check.is_touching()
    assert lowering.check.life_cycle_state == LifeCycleValue.SUCCEEDED


def test_a_lowering_in_which_nothing_ever_touched_still_fails():
    lowering = LoweringWithoutARobot(gap=0.05)

    with pytest.raises(NothingTouched):
        for _ in range(10):
            lowering.executor.tick()


def test_the_check_of_a_lowering_counts_the_touch_that_ends_it(
    plan_lowering_the_tool: Statechart,
):
    [touching] = plan_lowering_the_tool.get_nodes_by_type(node_type=BodiesTouch)
    [check] = plan_lowering_the_tool.get_nodes_by_type(
        node_type=TouchCheckAfterLowering
    )

    assert check.touching_while_lowering is touching
