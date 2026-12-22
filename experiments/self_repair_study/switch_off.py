"""
Runs a scenario a hand-written plan transformation was made for, with and without that
transformation, and records how it ends, what the diagnosis says and what it costs.
"""

from __future__ import annotations

import json
import sys
import time
from copy import deepcopy
from dataclasses import asdict, dataclass, field

import numpy as np

from coraplex.plans.executors import KinematicallySimulatedPlanExecutor
from coraplex.plans.failure_diagnosis.diagnosis import FailureDiagnoser
from coraplex.plans.plan_transformation import PlanRewriting, PlanTransformation
from coraplex.robot_plans import robot_specific_plan_transformations
from coraplex.robot_plans.actions.composite.transporting import TransportAction
from coraplex.robot_plans.actions.core.container import CloseAction
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction, ReachAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveTorsoAction,
    ParkArmsAction,
)
from coraplex.robot_plans.plan_transformations import (
    OpenDrawerBeforeMoveAndPickUp,
    ParkArmsBeforeFirstAction,
)
from cramph.composites import Sequence
from cramph.context import StatechartContext
from cramph.node import StatechartNode
from krrood.utils import recursive_subclasses
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import TorsoState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.robots.stretch import Stretch
from semantic_digital_twin.robots.tiago import Tiago
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Milk,
    Spoon,
)
from semantic_digital_twin.world import World
from test.conftest import _apartment_world_setup, world_with_urdf_factory
from test.coraplex_test.test_designator.test_multi_robot_action_designator import (
    _handle_annotation,
    heading_towards,
    left_or_only_arm,
    right_or_only_arm,
)
from test.plan_running import context_of, robot_extensions, statechart_of

# %% the record of one run


@dataclass(kw_only=True)
class RunRecord:
    """
    How one run of a scenario ended.
    """

    scenario: str
    """
    The scenario that ran.
    """

    switched_off: list[str]
    """
    The transformations left out.
    """

    failure: str | None = None
    """
    The failure the plan reported, None if it reported none.
    """

    message: str = ""
    """
    What the failure says.
    """

    diagnoses: list[str] = field(default_factory=list)
    """
    What the present diagnosis says about the failure.
    """

    measured: dict[str, float] = field(default_factory=dict)
    """
    What the scenario should have achieved, and the side effects of the motion.
    """

    compile_seconds: float = 0.0
    """
    Wall time spent building and compiling the plan.
    """

    run_seconds: float = 0.0
    """
    Wall time spent running it.
    """

    simulated_seconds: float = 0.0
    """
    Time that passed in the simulated world.
    """

    diagnosis_seconds: float = 0.0
    """
    Wall time spent on the diagnosis, its counterfactual retries included.
    """


# %% the scenarios


@dataclass(kw_only=True)
class ScenarioRunner:
    """
    One robot in the apartment, and the plans it runs there.
    """

    world: World
    """
    The world of the runs.
    """

    robot: AbstractRobot
    """
    The robot that runs the plans.
    """

    record: RunRecord
    """
    What is recorded.
    """

    plan_rewritings: list[PlanTransformation] = field(default_factory=list)
    """
    The transformations the plan itself brings along, before any is switched off.
    """

    avoids_collisions: bool = False
    """
    Whether the executor keeps the robot away from its surroundings, which is off by
    default.
    """

    top_drawer_positions: list[float] = field(default_factory=list)
    """
    How far the spoon's drawer stands open after every tick.
    """

    headings: list[float] = field(default_factory=list)
    """
    The heading of the base after every tick.
    """

    base_positions: list[np.ndarray] = field(default_factory=list)
    """
    The position of the base after every tick.
    """

    @classmethod
    def in_apartment(
        cls,
        *,
        robot_type: type[AbstractRobot],
        record: RunRecord,
        height: float = 0.0,
    ) -> ScenarioRunner:
        """
        :param robot_type: The robot to put into the apartment.
        :param record: What to record into.
        :param height: How far above the floor the robot stands, in metres, so that
            wheels modelled inside the floor do not count as a collision.
        :return: A runner for that robot.
        """
        world = _apartment_world_setup.__wrapped__()
        world.merge_world_at_pose(
            other=world_with_urdf_factory(robot_type),
            pose=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=1.5, y=2, z=height
            ),
        )
        [robot] = world.get_semantic_annotations_by_type(
            semantic_annotation_type=robot_type
        )
        return cls(world=world, robot=robot, record=record)

    def drive(self) -> StatechartNode:
        """
        :return: A drive to an open spot two metres from the origin.
        """
        return NavigateAction(
            planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                x=2.0, y=2.0, reference_frame=self.world.root
            )
        )

    def reach(self, *, x: float, y: float, yaw: float) -> StatechartNode:
        """
        :return: A reach for the milk from a base pose.
        """
        [milk] = self.world.get_semantic_annotations_by_type(
            semantic_annotation_type=Milk
        )
        milk.root.parent_connection.origin = (
            HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=1, y=-2, z=0.8, reference_frame=self.world.root
            )
        )
        drive = self.robot.root.parent_connection
        drive.origin = self.world.transform(
            spatial_object=Pose3Dimensional.from_xyz_rpy(
                x=x, y=y, yaw=yaw, reference_frame=self.world.root
            ),
            target_frame=drive.parent,
        ).to_coordinate_change()
        return ReachAction(
            grasp_candidate=GraspCandidate(
                graspable=milk, grasp_pose=Pose3Dimensional(reference_frame=milk.root)
            ),
            arm=self.robot.all_arms[0],
        )

    def close_drawer(self) -> StatechartNode:
        """
        :return: Closing a drawer that stands 30 cm open.
        """
        self.drawer.position = 0.3
        self.world.notify_state_change()
        handle = _handle_annotation(self.world, "handle_cab10_m")
        stand = (
            [1.5, 1.85, 0]
            if isinstance(self.robot, (Tiago, Stretch))
            else [1.65, 2.0, 0]
        )
        return Sequence(
            nodes=[
                MoveTorsoAction(torso_state=TorsoState.HIGH),
                ParkArmsAction(arms=self.robot.all_arms),
                NavigateAction(
                    planar_goal_pose=Pose2Dimensional.from_pose(
                        pose=heading_towards(
                            stand, handle.root.global_pose.position.to_np(), self.world
                        )
                    )
                ),
                CloseAction.from_handle(
                    handle=handle, arm=left_or_only_arm(self.robot)
                ),
            ]
        )

    def fetch_spoon(self) -> StatechartNode:
        """
        :return: Carrying the spoon out of its closed drawer to the table.
        """
        self.plan_rewritings = [OpenDrawerBeforeMoveAndPickUp()]
        [spoon] = self.world.get_semantic_annotations_by_type(
            semantic_annotation_type=Spoon
        )
        return Sequence(
            nodes=[
                MoveTorsoAction(torso_state=TorsoState.HIGH),
                ParkArmsAction(arms=self.robot.all_arms),
                TransportAction.from_graspable_by_closest_grasps(
                    graspable=spoon,
                    goal_pose=self.spoon_goal,
                    arm=right_or_only_arm(self.robot),
                    context=context_of(robot_extensions(self.robot)),
                ),
            ]
        )

    @property
    def spoon_goal(self) -> Pose3Dimensional:
        """
        :return: Where the spoon should end up.
        """
        return Pose3Dimensional.from_xyz_rpy(
            x=5.1, y=3.25, z=0.75, yaw=1.57, reference_frame=self.world.root
        )

    @property
    def drawer(self):
        """
        :return: The connection of the drawer that is closed.
        """
        return self.world.get_connection_by_name(name="cabinet10_drawer_middle_joint")

    @property
    def top_drawer(self):
        """
        :return: The connection of the drawer that holds the spoon.
        """
        return self.world.get_body_by_name(
            name="cabinet10_drawer_top"
        ).parent_connection

    # %% running

    def run(self, *, plan: StatechartNode, switched_off: list[str]) -> None:
        """
        Runs `plan` without the named transformations and fills :attr:`record`.

        :param plan: The plan to run.
        :param switched_off: The class names of the transformations to leave out.
        """
        started = time.time()
        rewritings = self.without(
            transformations=self.plan_rewritings, switched_off=switched_off
        )
        extensions = [
            *robot_extensions(self.robot),
            PlanRewriting(transformations=rewritings),
        ]
        executor = KinematicallySimulatedPlanExecutor(
            context=StatechartContext.with_extensions(
                world=self.world, extensions=robot_extensions(self.robot)
            )
        )
        executor = KinematicallySimulatedPlanExecutor(
            context=StatechartContext.with_extensions(
                world=self.world, extensions=extensions
            ),
            robot_adaptations=self.without(
                transformations=executor.robot_adaptations, switched_off=switched_off
            ),
            plan_adaptations=self.without(
                transformations=executor.plan_adaptations, switched_off=switched_off
            ),
            collision_avoidance=self.avoids_collisions,
        )
        executor.compile(statechart=statechart_of(executor, plan))
        self.record.compile_seconds = time.time() - started
        self.watch_base(executor=executor)
        started = time.time()
        outcome = executor.attempt()
        self.record.run_seconds = time.time() - started
        self.record.simulated_seconds = float(executor.time)
        self.measure()
        if outcome.failure is None:
            return
        self.record.failure = type(outcome.failure).__name__
        self.record.message = str(outcome.failure)[:1500]
        started = time.time()
        diagnoses = FailureDiagnoser.from_statechart(
            statechart=executor.statechart
        ).diagnose_failure(failure=outcome.failure)
        self.record.diagnosis_seconds = time.time() - started
        self.record.diagnoses = [
            f"{type(diagnosis).__name__}: {diagnosis.verdict}: {str(diagnosis)[:1500]}"
            for diagnosis in diagnoses
        ]

    @staticmethod
    def without(
        *, transformations: list[PlanTransformation], switched_off: list[str]
    ) -> list[PlanTransformation]:
        """
        :return: `transformations` but those whose class is named in `switched_off`.
        """
        return [
            transformation
            for transformation in transformations
            if type(transformation).__name__ not in switched_off
        ]

    def watch_base(self, *, executor: KinematicallySimulatedPlanExecutor) -> None:
        """
        Records where the base is after every tick of `executor`.
        """
        tick = executor.tick

        def recording_tick() -> None:
            tick()
            pose = self.robot.root.global_pose.to_np()
            self.headings.append(float(np.arctan2(pose[1, 0], pose[0, 0])))
            self.base_positions.append(pose[:2, 3].copy())
            self.top_drawer_positions.append(float(self.top_drawer.position))

        executor.tick = recording_tick

    def measure(self) -> None:
        """
        Fills in what the run achieved and how the base moved.
        """
        if not self.headings:
            return
        headings = np.unwrap([self.headings[0], *self.headings])
        positions = np.array([self.base_positions[0], *self.base_positions])
        steps = np.diff(positions, axis=0)
        facing = np.stack([np.cos(headings[:-1]), np.sin(headings[:-1])], axis=1)
        forward = np.sum(steps * facing, axis=1)
        sideways = steps[:, 1] * facing[:, 0] - steps[:, 0] * facing[:, 1]
        spoon = self.world.get_body_by_name(name="spoon.stl").global_pose.to_np()
        self.record.measured = {
            "heading_swing_degrees": float(np.degrees(np.ptp(headings))),
            "largest_base_step_metres": float(np.max(np.linalg.norm(steps, axis=1))),
            "forward_travel_metres": float(np.sum(np.abs(forward))),
            "sideways_travel_metres": float(np.sum(np.abs(sideways))),
            "base_x": float(positions[-1, 0]),
            "base_y": float(positions[-1, 1]),
            "drawer_position": float(self.drawer.position),
            "spoon_error_metres": float(
                np.linalg.norm(spoon[:3, 3] - self.spoon_goal.to_np()[:3, 3])
            ),
            "spoon_drawer_widest_metres": max(self.top_drawer_positions),
            "ticks": len(self.headings),
        }


# %% command line


if __name__ == "__main__":
    robots = {"stretch": Stretch, "pr2": PR2, "tiago": Tiago}
    scenarios = {
        "drive": lambda runner: runner.drive(),
        "reach": lambda runner: runner.reach(x=0.33, y=-1.98, yaw=np.pi / 2),
        "reach_short": lambda runner: runner.reach(x=0.33, y=-2.2, yaw=np.pi / 2),
        "reach_facing_away": lambda runner: runner.reach(x=0.4, y=-2.3, yaw=0.0),
        "close_drawer": lambda runner: runner.close_drawer(),
        "fetch_spoon": lambda runner: runner.fetch_spoon(),
    }
    scenario, robot_name, *names = sys.argv[1:]
    avoids_collisions = "--avoid-collisions" in names
    unconditional = [
        name.removeprefix("--always=") for name in names if name.startswith("--always=")
    ]
    ignores_containers = "--without-container-exception" in names
    names = [name for name in names if not name.startswith("--")]
    run_record = RunRecord(
        scenario=f"{scenario}/{robot_name}"
        + ("/avoiding collisions" if avoids_collisions else "")
        + "".join(f"/always {name}" for name in unconditional)
        + ("/without the container exception" if ignores_containers else ""),
        switched_off=names,
    )
    scenario_runner = ScenarioRunner.in_apartment(
        robot_type=robots[robot_name],
        record=run_record,
        height=0.005 if avoids_collisions else 0.0,
    )
    scenario_runner.avoids_collisions = avoids_collisions
    if ignores_containers:
        # no node is of this new type, so the exception never holds
        robot_specific_plan_transformations.MovesContainerByItsHandle = type(
            "NoNode", (), {}
        )
    for transformation_type in recursive_subclasses(PlanTransformation):
        if transformation_type.__name__ in unconditional:
            transformation_type.is_applicable = lambda self, *, plan_node: True
    scenario_runner.run(plan=scenarios[scenario](scenario_runner), switched_off=names)
    print("RECORD " + json.dumps(asdict(run_record)))
