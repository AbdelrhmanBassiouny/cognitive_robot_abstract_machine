"""
Closing the PandaOmron's fingers until both touch a body, and checking that they do.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from coraplex.plans.executors import PlanOutcome
from cramph.composites import Sequence as SequenceOfSteps
from cramph.node import StatechartNode
from cramph.statechart import Statechart
from experiments.robocasa_atomic_tasks.exceptions import NotBetweenTheFingers
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron
from experiments.robocasa_atomic_tasks.skills import (
    BodyContacts,
    CloseUntilBothFingersTouchAction,
    HeldCheck,
)
from semantic_digital_twin.datastructures.definitions import GripperState
from semantic_digital_twin.robots.robot_part_mixins import HasTwoFingers
from semantic_digital_twin.world_description.geometry import Scale
from semantic_digital_twin.world_description.world_entity import Body

from ...plan_running import robot_extensions, simulated_executor
from ...statechart_json_round_trip import StatechartSentThroughJSON
from .conftest import box_body

# %% a neck between the fingers


@dataclass(kw_only=True)
class NeckBetweenTheFingers:
    """
    The open hand of the PandaOmron around the neck of a bottle.
    """

    robot: PandaOmron
    """
    The robot, whose world holds the neck.
    """

    neck: Body
    """
    The neck, standing still relative to the hand.
    """

    @classmethod
    def from_width(
        cls, *, width: float, distance_from_the_middle: float = 0.0
    ) -> NeckBetweenTheFingers:
        """
        :param width: How wide the neck is between the fingers, in metres.
        :param distance_from_the_middle: How far along the closing axis the neck stands
            from the middle between the fingers, in metres.
        :return: The open hand around a neck of this width.
        """
        robot = PandaOmron.from_description()
        [arm] = robot.all_arms
        gripper = arm.end_effector
        gripper.get_joint_state_by_type(state_type=GripperState.OPEN).apply_to(
            world=robot._world
        )
        middle = gripper.fingertips.tool_P_grasp.to_np()[:3]
        closing_axis = gripper.fingertips.closing_axis.to_np()[:3]
        x, y, z = np.where(np.abs(closing_axis) > 0.5, width, 0.01)
        with robot._world.modify_world():
            neck = box_body(
                robot._world,
                gripper.tool_frame,
                "neck",
                Scale(x=x, y=y, z=z),
                middle + distance_from_the_middle * closing_axis,
            )
        return cls(robot=robot, neck=neck)

    @property
    def gripper(self) -> HasTwoFingers:
        """
        The hand around the neck.
        """
        [arm] = self.robot.all_arms
        return arm.end_effector

    def outcome_of(self, *, step: StatechartNode) -> PlanOutcome:
        """
        :param step: The only step of a plan.
        :return: How the plan ended.
        """
        executor = simulated_executor(
            robot_extensions(self.robot), collision_avoidance=False, plan_adaptations=[]
        )
        statechart = Statechart(context=executor.context)
        statechart.add_node(node=SequenceOfSteps(nodes=[step]))
        executor.compile(statechart=statechart)
        return executor.attempt()

    def fingers_touching(self) -> int:
        """
        :return: How many fingers touch the neck.
        """
        contacts = BodyContacts(world=self.robot._world)
        return sum(
            contacts.touch(bodies, [self.neck])
            for bodies in self.gripper.bodies_of_each_finger
        )


# %% closing


def test_a_finger_is_made_of_the_bodies_it_shares_with_no_other(
    panda_omron: PandaOmron,
):
    [arm] = panda_omron.all_arms
    gripper = arm.end_effector

    bodies_of_each_finger = gripper.bodies_of_each_finger

    assert [bodies[-1] for bodies in bodies_of_each_finger] == [
        finger.tip for finger in gripper.fingers
    ]
    [first, second] = bodies_of_each_finger
    assert set(first).isdisjoint(second)
    assert gripper.fingers[0].root not in first


@pytest.mark.parametrize(
    ("width", "distance_from_the_middle"), [(0.03, 0.0), (0.05, 0.0), (0.05, 0.01)]
)
def test_the_fingers_close_until_both_touch(
    width: float, distance_from_the_middle: float
):
    scene = NeckBetweenTheFingers.from_width(
        width=width, distance_from_the_middle=distance_from_the_middle
    )
    assert scene.fingers_touching() == 0

    outcome = scene.outcome_of(
        step=CloseUntilBothFingersTouchAction(
            two_finger_gripper=scene.gripper, body=scene.neck
        )
    )

    assert outcome.succeeded, outcome.failure
    assert scene.fingers_touching() == 2
    # nothing stops the fingers here, so they go on until the plan has seen the touch
    assert scene.gripper.fingertips.separation == pytest.approx(
        width - 2 * distance_from_the_middle, abs=0.015
    )


# %% checking that the body is held


def test_fingers_that_both_touch_hold_the_body():
    scene = NeckBetweenTheFingers.from_width(width=0.08)

    outcome = scene.outcome_of(
        step=HeldCheck(two_finger_gripper=scene.gripper, body=scene.neck)
    )

    assert scene.fingers_touching() == 2
    assert outcome.succeeded, outcome.failure


@pytest.mark.parametrize(
    ("distance_from_the_middle", "fingers_touching"), [(0.0, 0), (0.03, 1)]
)
def test_a_body_not_touched_by_both_fingers_is_not_held(
    distance_from_the_middle: float, fingers_touching: int
):
    scene = NeckBetweenTheFingers.from_width(
        width=0.03, distance_from_the_middle=distance_from_the_middle
    )

    outcome = scene.outcome_of(
        step=HeldCheck(two_finger_gripper=scene.gripper, body=scene.neck)
    )

    assert scene.fingers_touching() == fingers_touching
    assert isinstance(outcome.failure, NotBetweenTheFingers)
    assert outcome.failure.body is scene.neck
    assert outcome.failure.separation == scene.gripper.fingertips.separation


# %% storing a plan that closes the hand


def test_a_plan_closing_on_a_body_survives_its_json():
    scene = NeckBetweenTheFingers.from_width(width=0.03)
    executor = simulated_executor(robot_extensions(scene.robot))
    statechart = Statechart(context=executor.context)
    statechart.add_node(
        node=CloseUntilBothFingersTouchAction(
            two_finger_gripper=scene.gripper, body=scene.neck
        )
    )
    statechart.add_node(
        node=HeldCheck(two_finger_gripper=scene.gripper, body=scene.neck)
    )

    sent = StatechartSentThroughJSON.received_in(
        sent=statechart, context=executor.context
    )

    assert sent.write_received_document() == sent.sent_document
