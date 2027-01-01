"""
Tests of backing the base off where something solid stands behind it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from coraplex.plans.context_extensions import RobotAccess
from coraplex.plans.executors import PlanOutcome
from cramph.composites import Sequence as SequenceOfSteps
from cramph.context import StatechartContext
from cramph.node import StatechartNode
from cramph.statechart import Statechart
from experiments.robocasa_atomic_tasks.exceptions import NoRoomToBackOff
from experiments.robocasa_atomic_tasks.panda_omron import PandaOmron
from experiments.robocasa_atomic_tasks.sink_actions import BackOffAction, Extent
from krrood.entity_query_language.factories import a
from krrood.entity_query_language.query.match import Match
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.specifications.robots import RobotSpecification
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.geometry import Scale
from semantic_digital_twin.world_description.world_entity import Body

from ...plan_running import robot_extensions, simulated_executor
from ...statechart_json_round_trip import StatechartSentThroughJSON
from .conftest import box_body

# %% a robot in front of a wall


@dataclass(kw_only=True)
class RobotBeforeAWall:
    """
    The PandaOmron with its back to a wall.
    """

    robot: PandaOmron
    """
    The robot, whose world holds the wall.
    """

    gap: float
    """
    How far the wall stands behind the robot's base, in metres.
    """

    @classmethod
    def from_gap(cls, *, gap: float) -> RobotBeforeAWall:
        """
        :param gap: How far the wall stands behind the robot's base, in metres.
        :return: The robot at the origin of a world of nothing else but that wall.
        """
        world = World()
        with world.modify_world():
            kitchen = Body(name=PrefixedName(name="kitchen"))
            world.add_kinematic_structure_entity(kinematic_structure_entity=kitchen)
        robot = RobotSpecification(semantic_annotation_type=PandaOmron).spawn(
            world=world
        )
        back = min(
            Extent.from_body(body, robot.root, np.eye(3)).lower[0]
            for body in robot.mobile_base.bodies_with_collision
        )
        thickness = 0.1
        with world.modify_world():
            box_body(
                world,
                kitchen,
                "wall",
                Scale(x=thickness, y=3.0, z=1.0),
                np.array([back - gap - thickness / 2, 0.0, 0.5]),
            )
        world.collision_manager.update_collision_matrix()
        return cls(robot=robot, gap=gap)

    def outcome_of(self, *, step: StatechartNode | Match) -> PlanOutcome:
        """
        :param step: The only step of a plan, driving the base as it is driven in physics
            rather than setting it down at its goal.
        :return: How the plan ended.
        """
        executor = simulated_executor(
            robot_extensions(self.robot), collision_avoidance=True, plan_adaptations=[]
        )
        statechart = Statechart(context=executor.context)
        statechart.add_node(node=SequenceOfSteps(nodes=[step]))
        executor.compile(statechart=statechart)
        return executor.attempt()

    def distance_gone(self) -> float:
        """
        :return: How far the base went back from the origin, in metres.
        """
        return -self.robot.root.global_pose.to_np()[0, 3]


# %% less room than asked for


def test_backing_off_stops_short_of_what_stands_behind():
    scene = RobotBeforeAWall.from_gap(gap=0.12)

    outcome = scene.outcome_of(step=BackOffAction(distance=0.3))

    assert outcome.succeeded, outcome.failure
    assert 0.06 < scene.distance_gone() < scene.gap


def test_a_statement_backing_off_stops_short_of_what_stands_behind():
    """
    A statement tries its action in a copy of the world before it runs it, so it has to
    stop short there too.
    """
    scene = RobotBeforeAWall.from_gap(gap=0.12)

    outcome = scene.outcome_of(step=a(BackOffAction)(distance=0.3))

    assert outcome.succeeded, outcome.failure
    assert 0.06 < scene.distance_gone() < scene.gap


def test_a_statement_backs_off_for_as_long_as_the_base_gets_further():
    """
    A statement gives up on an action that gets nowhere for 5 s; backing off this far
    takes longer than that, but gets somewhere all the time.
    """
    scene = RobotBeforeAWall.from_gap(gap=3.0)

    outcome = scene.outcome_of(step=a(BackOffAction)(distance=2.0))

    assert outcome.succeeded, outcome.failure
    assert scene.distance_gone() == pytest.approx(2.0, abs=0.01)


# %% no room at all


def test_backing_off_without_room_fails_naming_what_is_in_the_way():
    scene = RobotBeforeAWall.from_gap(gap=0.03)

    outcome = scene.outcome_of(step=BackOffAction(distance=0.3))

    assert isinstance(outcome.failure, NoRoomToBackOff)
    assert outcome.failure.bodies_in_the_way == ["wall"]


# %% storing a plan that backs off


def test_a_plan_backing_off_survives_its_json():
    robot = RobotBeforeAWall.from_gap(gap=1.0).robot
    statechart = Statechart(
        context=StatechartContext.with_extensions(
            world=robot._world, extensions=[RobotAccess(robot=robot)]
        )
    )
    statechart.add_node(node=BackOffAction(distance=0.3))

    sent = StatechartSentThroughJSON.received_in(
        sent=statechart, context=statechart.context
    )

    assert sent.write_received_document() == sent.sent_document


# %% room for the whole way


def test_backing_off_goes_the_whole_way_where_there_is_room():
    scene = RobotBeforeAWall.from_gap(gap=1.0)

    outcome = scene.outcome_of(step=BackOffAction(distance=0.3))

    assert outcome.succeeded, outcome.failure
    assert scene.distance_gone() == pytest.approx(0.3, abs=0.01)
