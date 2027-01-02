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


def object_shaped_like_an_l(*, edge: float) -> Milk:
    """
    :param edge: The edge of each of the three cubes the object is made of.
    :return: An object in a world of its own that is twice the edge wide across its
        straight sides, and wider across the narrow one of its principal axes.
    """
    world = World()
    with world.modify_world():
        root = Body(name=PrefixedName(name="kitchen"))
        world.add_kinematic_structure_entity(kinematic_structure_entity=root)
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
                    x=1.0, z=0.9, yaw=0.3, reference_frame=root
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
    graspable = object_shaped_like_an_l(edge=edge)

    grasps = grasps_from_above(graspable).across_each_side_from_straight_above(
        graspable=graspable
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


def job_of_taking(
    *, graspable: Milk, robot: PandaOmron
) -> MoveFromTheCounterOntoTheOvenTray:
    """
    :param graspable: The object to take.
    :param robot: The robot that takes it.
    :return: The job, in an episode that stops at the first step.
    """
    [arm] = robot.all_arms
    return MoveFromTheCounterOntoTheOvenTray(
        episode=EpisodeThatStopsAtTheFirstStep(
            arm=arm,
            grasps=grasps_from_above(graspable),
            world=graspable.root._world,
        ),
        graspable=graspable,
        plate=graspable.root,
        tray=graspable.root,
        oven=graspable.root,
    )


def test_the_hand_reaches_across_a_side_that_fits(panda_omron: PandaOmron):
    graspable = object_shaped_like_an_l(edge=0.038)
    job = job_of_taking(graspable=graspable, robot=panda_omron)
    opening = job.episode.arm.end_effector.separation_when_open
    assert HorizontalFootprint.from_body(graspable.root).width > opening

    outcome = job.attempt()

    assert isinstance(outcome.failure, HandStopped)
    [reach] = job.episode.asked_for
    [narrowest, *_] = job.episode.grasps.across_each_side_from_straight_above(
        graspable=graspable
    )
    assert narrowest.width_along_closing_axis < opening
    expected = job.pose_above_the_object(grasp=narrowest)
    np.testing.assert_allclose(reach.goal.to_np(), expected.to_np(), atol=1e-9)


def test_an_object_too_wide_on_every_side_is_refused_before_the_hand_moves(
    panda_omron: PandaOmron,
):
    edge = 0.05
    graspable = object_shaped_like_an_l(edge=edge)
    job = job_of_taking(graspable=graspable, robot=panda_omron)

    outcome = job.attempt()

    assert isinstance(outcome.failure, NoGraspFits)
    assert outcome.failure.body is graspable.root
    assert outcome.failure.narrowest_width == pytest.approx(2 * edge)
    assert outcome.failure.opening == job.episode.arm.end_effector.separation_when_open
    assert job.episode.asked_for == []
