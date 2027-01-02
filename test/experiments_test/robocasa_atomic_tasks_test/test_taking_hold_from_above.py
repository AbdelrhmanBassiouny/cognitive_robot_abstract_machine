"""
Choosing the side by which the object of RoboCasa's PickPlaceCounterToOven is taken from
above, before the hand moves.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pytest

from coraplex.plans.executors import PlanOutcome
from coraplex.plans.failures import PlanFailure
from experiments.robocasa_atomic_tasks.counter_to_oven import (
    MoveFromTheCounterOntoTheOvenTray,
)
from experiments.robocasa_atomic_tasks.exceptions import NoGraspFits
from experiments.robocasa_atomic_tasks.geometry import BodyBounds, HorizontalFootprint
from experiments.robocasa_atomic_tasks.grasps import KitchenGrasps
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron
from semantic_digital_twin.robots.robot_parts import Arm
from semantic_digital_twin.semantic_annotations.semantic_annotations import Milk
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import FixedConnection
from semantic_digital_twin.world_description.geometry import Box, Scale
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body

# %% an object that is no box


def object_shaped_like_an_l(*, world: World, edge: float, yaw: float = 0.3) -> Milk:
    """
    :param world: The world the object is added to.
    :param edge: The edge of each of the three cubes the object is made of.
    :param yaw: How far the object is turned about the vertical, in radians.
    :return: An object fixed to the root of the world that is twice the edge wide across its
        straight sides, and wider across the narrow one of its principal axes.
    """
    root = world.root
    with world.modify_world():
        body = Body(name=PrefixedName(name="l_shape"))
        body.collision = ShapeCollection(
            shapes=[
                Box(
                    scale=Scale(x=edge, y=edge, z=edge),
                    origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                        x=x, y=y, reference_frame=body
                    ),
                )
                for x, y in ((0.0, 0.0), (edge, 0.0), (0.0, edge))
            ],
            reference_frame=body,
        )
        world.add_connection(
            connection=FixedConnection(
                parent=root,
                child=body,
                parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=1.0, z=0.9, yaw=yaw, reference_frame=root
                ),
            )
        )
        milk = Milk(root=body)
        world.add_semantic_annotation(semantic_annotation=milk)
    return milk


def grasps_from_above(graspable: Milk) -> KitchenGrasps:
    """
    :param graspable: The object that is grasped.
    :return: The grasps of a robot facing the object's world along its x-axis.
    """
    return KitchenGrasps(
        bounds=BodyBounds(graspable.root._world),
        kitchen_direction=np.array([1.0, 0.0, 0.0]),
    )


def test_the_sides_are_offered_the_narrowest_first():
    edge = 0.038
    world = PandaOmron.from_description()._world
    graspable = object_shaped_like_an_l(world=world, edge=edge)

    grasps = grasps_from_above(graspable).across_each_side_from_straight_above(
        graspable=graspable, hand_closing_axis=np.array([1.0, 0.0, 0.0])
    )

    widths = [grasp.width_along_closing_axis for grasp in grasps]
    assert widths[0] == pytest.approx(2 * edge)
    assert widths == pytest.approx(sorted(widths))
    assert widths[0] < HorizontalFootprint.from_body(graspable.root).width
    for grasp in grasps:
        np.testing.assert_allclose(
            grasp.world_T_grasp.to_np()[:3, 0], [0.0, 0.0, -1.0], atol=1e-9
        )


# %% taking hold


class HandStopped(PlanFailure):
    """
    Raised to end the job at the first step the robot is asked for.
    """

    def error_message(self) -> str:
        return "The hand stopped."

    def suggest_correction(self) -> str:
        return ""


@dataclass(kw_only=True)
class EpisodeThatStopsAtTheFirstStep:
    """
    Mimics an episode, and keeps the steps it is asked to run instead of running them.
    """

    arm: Arm
    """
    The arm the job is done with.
    """

    grasps: KitchenGrasps
    """
    The grasps on the object.
    """

    world: World
    """
    The world of the object.
    """

    asked_for: list[object] = field(default_factory=list)
    """
    The steps the job asked for.
    """

    def run(self, steps: list[object]) -> PlanOutcome:
        """
        :param steps: The steps to keep.
        :return: That the hand stopped.
        """
        self.asked_for.extend(steps)
        return PlanOutcome(failure=HandStopped())


def job_of_taking_an_l_shape(
    *, edge: float, yaw: float = 0.3
) -> MoveFromTheCounterOntoTheOvenTray:
    """
    :param edge: The edge of each of the three cubes the object is made of.
    :param yaw: How far the object is turned about the vertical, in radians.
    :return: The job of taking the object, in an episode that stops at the first step.
    """
    robot = PandaOmron.from_description()
    graspable = object_shaped_like_an_l(world=robot._world, edge=edge, yaw=yaw)
    [arm] = robot.all_arms
    return MoveFromTheCounterOntoTheOvenTray(
        episode=EpisodeThatStopsAtTheFirstStep(
            arm=arm, grasps=grasps_from_above(graspable), world=robot._world
        ),
        graspable=graspable,
        plate=graspable.root,
        tray=graspable.root,
        oven=graspable.root,
    )


def test_the_hand_reaches_across_a_side_that_fits():
    edge = 0.038
    job = job_of_taking_an_l_shape(edge=edge)
    gripper = job.episode.arm.end_effector
    principal_width = HorizontalFootprint.from_body(job.graspable.root).width
    assert 2 * edge < gripper.separation_when_open < principal_width

    outcome = job.attempt()

    assert isinstance(outcome.failure, HandStopped)
    [reach] = job.episode.asked_for
    world_T_reach = reach.goal.to_np()
    closing_axis = world_T_reach[:3, :3] @ gripper.fingertips.closing_axis.to_np()[:3]
    object_sides = job.graspable.root.global_pose.to_np()[:3, :2]
    assert max(abs(closing_axis @ object_sides)) == pytest.approx(1.0)


@pytest.mark.parametrize("yaw", [0.3, 0.3 + np.pi / 2, 0.3 + np.pi, 0.3 - np.pi / 2])
def test_the_hand_never_turns_more_than_a_quarter_to_take_a_side(yaw: float):
    job = job_of_taking_an_l_shape(edge=0.038, yaw=yaw)
    gripper = job.episode.arm.end_effector
    tool_V_closing = gripper.fingertips.closing_axis.to_np()[:3]
    closing_axis_before = (
        gripper.tool_frame.global_pose.to_np()[:3, :3] @ tool_V_closing
    )

    job.attempt()

    [reach] = job.episode.asked_for
    assert reach.goal.to_np()[:3, :3] @ tool_V_closing @ closing_axis_before >= 0.0


def test_an_object_too_wide_on_every_side_is_refused_before_the_hand_moves():
    edge = 0.05
    job = job_of_taking_an_l_shape(edge=edge)

    outcome = job.attempt()

    assert isinstance(outcome.failure, NoGraspFits)
    assert outcome.failure.body is job.graspable.root
    assert outcome.failure.narrowest_width == pytest.approx(2 * edge)
    assert outcome.failure.opening == job.episode.arm.end_effector.separation_when_open
    assert job.episode.asked_for == []
