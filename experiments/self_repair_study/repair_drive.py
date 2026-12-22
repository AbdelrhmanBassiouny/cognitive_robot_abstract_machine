"""
Tries every small change a tool could propose for the drive that stalls on a
differential drive, on several goals and robots, and judges each by the pose reached.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field

import numpy as np
from typing_extensions import Any

from coraplex.plans.executors import KinematicallySimulatedPlanExecutor
from coraplex.plans.plan_transformation import ConfigurationTransformation
from coraplex.robot_plans.actions.core.navigation import DrivesBase, NavigateAction
from cramph.composites import Parallel, Sequence
from cramph.context import StatechartContext
from giskardpy.motion_statechart.tasks.drive_tasks import (
    BaseOrientation,
    BasePosition,
    HolonomicBaseGoal,
    MobileBasePoseGoal,
)
from krrood.utils import recursive_subclasses
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.robots.stretch import Stretch
from semantic_digital_twin.robots.tiago import Tiago
from test.conftest import world_with_urdf_factory
from test.coraplex_test.world_snapshot import WorldSnapshot
from test.plan_running import robot_extensions, statechart_of

# %% structural edits of the goal the drive uses


@dataclass(eq=False, repr=False, kw_only=True)
class EditedHolonomicBaseGoal(HolonomicBaseGoal):
    """
    The default drive goal with its two tasks rearranged, as an edit of its source would.
    """

    def _tasks(self, *, task_parameters: dict[str, Any]) -> tuple:
        """
        :return: The position and the orientation task of the default goal.
        """
        return (
            BasePosition(
                name="position", threshold=self.position_threshold, **task_parameters
            ),
            BaseOrientation(
                name="orientation",
                threshold=self.orientation_threshold,
                **task_parameters,
            ),
        )


@dataclass(eq=False, repr=False, kw_only=True)
class WithoutOrientation(EditedHolonomicBaseGoal):
    """
    Drops the task the present diagnosis blames.
    """

    def _create_motion(self, *, task_parameters: dict[str, Any]) -> None:
        position, _ = self._tasks(task_parameters=task_parameters)
        self.parallel = Parallel(name="edited", nodes=[position])


@dataclass(eq=False, repr=False, kw_only=True)
class PositionThenOrientation(EditedHolonomicBaseGoal):
    """
    Runs the two tasks one after the other, the position first.
    """

    def _create_motion(self, *, task_parameters: dict[str, Any]) -> None:
        self.parallel = Sequence(
            name="edited", nodes=list(self._tasks(task_parameters=task_parameters))
        )


@dataclass(eq=False, repr=False, kw_only=True)
class OrientationThenPosition(EditedHolonomicBaseGoal):
    """
    Runs the two tasks one after the other, the orientation first.
    """

    def _create_motion(self, *, task_parameters: dict[str, Any]) -> None:
        position, orientation = self._tasks(task_parameters=task_parameters)
        self.parallel = Sequence(name="edited", nodes=[orientation, position])


# %% the candidates


@dataclass(kw_only=True)
class SettingsChange(ConfigurationTransformation[DrivesBase]):
    """
    Changes settings of a drive before it expands.
    """

    description: str
    """
    What is changed.
    """

    settings: dict[str, Any] = field(default_factory=dict)
    """
    The new value of each changed field.
    """

    def is_applicable(self, *, plan_node: DrivesBase) -> bool:
        return True

    def apply(self, *, plan_node: DrivesBase) -> None:
        for name, value in self.settings.items():
            setattr(plan_node, name, value)


def candidates() -> list[SettingsChange]:
    """
    :return: No change, every other value of the field that picks the goal, every
        rearrangement of the default goal's tasks, and looser tolerances.
    """
    edits = [WithoutOrientation, PositionThenOrientation, OrientationThenPosition]
    library = [
        goal
        for goal in recursive_subclasses(MobileBasePoseGoal)
        if not goal.__abstractmethods__
        and goal not in edits
        and goal is not EditedHolonomicBaseGoal
    ]
    default = NavigateAction(planar_goal_pose=Pose2Dimensional.from_xy_yaw())
    return [
        SettingsChange(description="no change"),
        *(
            SettingsChange(
                description=f"base_goal_type = {goal.__name__}",
                settings={"base_goal_type": goal},
            )
            for goal in [*library, *edits]
        ),
        *(
            SettingsChange(
                description=f"{name} x {factor}",
                settings={name: getattr(default, name) * factor},
            )
            for name in ("position_threshold", "orientation_threshold")
            for factor in (3, 30)
        ),
    ]


# %% trying one candidate


@dataclass(kw_only=True)
class DriveTrial:
    """
    Tries candidates on one robot, always from the same state.
    """

    robot: AbstractRobot
    """
    The robot that drives.
    """

    snapshot: WorldSnapshot
    """
    The state every trial starts from.
    """

    goals: list[tuple[float, float, float]] = field(
        default_factory=lambda: [
            (2.0, 2.0, 0.0),
            (1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0),
            (-1.0, 0.5, 1.5),
            (0.5, -1.0, -3.0),
            (0.05, 0.4, 0.3),
        ]
    )
    """
    The planar goals, as x, y and yaw in metres and radians.
    """

    def try_change(self, *, change: SettingsChange) -> dict[str, Any]:
        """
        :param change: The change to try.
        :return: How many goals the plan claimed, how many the base truly reached, how
            fast the base moved at most and what the trials cost.
        """
        claimed = reached = 0
        fastest = 0.0
        started = time.time()
        for goal in self.goals:
            self.snapshot.restore()
            success, error, step = self.drive_to(goal=goal, change=change)
            claimed += success
            reached += error[0] < 0.05 and error[1] < 0.05
            fastest = max(fastest, step)
        return {
            "change": change.description,
            "claimed": int(claimed),
            "reached": int(reached),
            "of": len(self.goals),
            "largest_step_metres": round(fastest, 3),
            "seconds": round(time.time() - started, 2),
        }

    def drive_to(
        self, *, goal: tuple[float, float, float], change: SettingsChange
    ) -> tuple[bool, tuple[float, float], float]:
        """
        :return: Whether the plan claims success, how far the base is from the goal in
            metres and radians, and its largest step in one tick.
        """
        world = self.robot._world
        executor = KinematicallySimulatedPlanExecutor(
            context=StatechartContext.with_extensions(
                world=world, extensions=robot_extensions(self.robot)
            ),
            robot_adaptations=[change],
            plan_adaptations=[],
        )
        x, y, yaw = goal
        action = NavigateAction(
            planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                x=x, y=y, yaw=yaw, reference_frame=world.root
            )
        )
        positions = [self.robot.root.global_pose.to_np()[:2, 3].copy()]
        executor.compile(statechart=statechart_of(executor, action))
        tick = executor.tick

        def recording_tick() -> None:
            tick()
            positions.append(self.robot.root.global_pose.to_np()[:2, 3].copy())

        executor.tick = recording_tick
        outcome = executor.attempt()
        positions.append(self.robot.root.global_pose.to_np()[:2, 3].copy())
        actual = self.robot.root.global_pose.to_np()
        wanted = self.robot.mobile_base.pose_facing(
            heading=action.planar_goal_pose
        ).to_np()
        turned = actual[:2, :2].T @ wanted[:2, :2]
        return (
            outcome.failure is None,
            (
                float(np.linalg.norm(actual[:2, 3] - wanted[:2, 3])),
                float(abs(np.arctan2(turned[1, 0], turned[0, 0]))),
            ),
            float(np.max(np.linalg.norm(np.diff(positions, axis=0), axis=1))),
        )


if __name__ == "__main__":
    robot_type = {"stretch": Stretch, "pr2": PR2, "tiago": Tiago}[sys.argv[1]]
    robot_world = world_with_urdf_factory(robot_type)
    [one_robot] = robot_world.get_semantic_annotations_by_type(
        semantic_annotation_type=robot_type
    )
    trial = DriveTrial(
        robot=one_robot, snapshot=WorldSnapshot.capture(world=robot_world)
    )
    for candidate in candidates():
        result = trial.try_change(change=candidate)
        print("TRIAL " + json.dumps({"robot": sys.argv[1], **result}), flush=True)
