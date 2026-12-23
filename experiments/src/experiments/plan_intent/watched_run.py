"""
Runs a plan without ROS and records what happens on the way.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from cramph.composites import Sequence
from cramph.data_types import LifeCycleValue, ObservationStateValue
from cramph.executor import StatechartExecutor, TickingExecutorExtension
from cramph.statechart import Statechart
from experiments.plan_intent.scene import IntentScene
from giskardpy.motion_control import MotionControl
from giskardpy.motion_statechart.graph_node import EndMotion
from giskardpy.motion_statechart.monitors.progress_monitors import StillProgressing
from giskardpy.qp.qp_controller_config import QPControllerConfig
from semantic_digital_twin.collision_checking.collision_matrix import (
    CollisionCheck,
    CollisionMatrix,
)
from semantic_digital_twin.world_description.world_entity import Body

# %% what is recorded


@dataclass(frozen=True, kw_only=True)
class Touch:
    """
    Something that moves touched something else while a step ran.
    """

    position: int
    """
    The position of the step in the full plan.
    """

    moving: str
    """
    The name of the robot, or of the thing it held.
    """

    obstacle: str
    """
    The name of what was touched.
    """


@dataclass(frozen=True, kw_only=True)
class HeldDuring:
    """
    An object held while a step ran.
    """

    position: int
    """
    The position of the step in the full plan.
    """

    held: str
    """
    The name of the object.
    """


@dataclass(kw_only=True)
class RunRecord:
    """
    What happened while one plan ran.
    """

    touches: set[Touch] = field(default_factory=set)
    """
    Everything that was touched.
    """

    largest_tilts: dict[HeldDuring, float] = field(default_factory=dict)
    """
    How far each held object tilted at most, in radians.
    """

    unfinished_position: int | None = None
    """
    The position in the full plan of the step that did not come to its end, if any.
    """

    final_positions: dict[str, np.ndarray] = field(default_factory=dict)
    """
    Where each object that can be carried was in the world when the run ended.
    """

    @property
    def without_the_way(self) -> RunRecord:
        """
        What is left of this record if only the end of the run is looked at.
        """
        return RunRecord(
            unfinished_position=self.unfinished_position,
            final_positions=self.final_positions,
        )


# %% watching a run


@dataclass(eq=False, kw_only=True)
class RunWatcher(TickingExecutorExtension):
    """
    Records after every tick what is touched and how held objects are turned.
    """

    scene: IntentScene
    """
    The scene the plan runs in.
    """

    plan: Sequence
    """
    The plan that runs.
    """

    positions: list[int]
    """
    The position in the full plan of each step of :attr:`plan`.
    """

    record: RunRecord = field(default_factory=RunRecord, init=False)
    """
    What was recorded so far.
    """

    running_position: int = field(init=False)
    """
    The position in the full plan of the step that ran last.
    """

    def __post_init__(self) -> None:
        """
        Takes the first step for the running one until a step runs.
        """
        self.running_position = self.positions[0]

    def after_tick(self, *, executor: StatechartExecutor) -> None:
        """
        Differs from :meth:`TickingExecutorExtension.after_tick` in recording.
        """
        for position, step in zip(self.positions, self.plan.nodes, strict=True):
            if step.life_cycle_state == LifeCycleValue.RUNNING:
                self.running_position = position
        held_bodies = self._held_bodies()
        self._record_touches(held_bodies=held_bodies)
        self._record_tilts(held_bodies=held_bodies)

    def _held_bodies(self) -> list[Body]:
        """
        :return: The objects hanging off a hand of the robot.
        """
        return [
            body
            for arm in self.scene.robot.all_arms
            for body in arm.end_effector.held_bodies
            if body is self.scene.milk.root
        ]

    def _record_touches(self, *, held_bodies: list[Body]) -> None:
        """
        :param held_bodies: The objects the robot holds now, which move with it.
        """
        robot = self.scene.robot
        robot_bodies = {
            body
            for body in robot.bodies
            if body.has_collision() and body not in held_bodies
        }
        obstacles = [
            body
            for body in self.scene.world.bodies_with_collision
            if body not in robot_bodies and body not in held_bodies
        ]
        contacts = (
            self.scene.world.collision_manager.collision_detector.check_collisions(
                collision_matrix=CollisionMatrix(
                    collision_checks={
                        CollisionCheck.create_for_bodies_with_collision(
                            body_a=moving, body_b=obstacle, distance=0.0
                        )
                        for moving in [*robot_bodies, *held_bodies]
                        for obstacle in obstacles
                    }
                )
            ).contacts
        )
        for contact in contacts:
            if contact.distance > 0:
                continue
            [obstacle] = {contact.body_a, contact.body_b} & set(obstacles)
            [moving] = {contact.body_a, contact.body_b} - {obstacle}
            self.record.touches.add(
                Touch(
                    position=self.running_position,
                    moving=str(
                        robot.name.name if moving in robot_bodies else moving.name.name
                    ),
                    obstacle=str(obstacle.name.name),
                )
            )

    def _record_tilts(self, *, held_bodies: list[Body]) -> None:
        """
        :param held_bodies: The objects the robot holds now.
        """
        for body in held_bodies:
            held_during = HeldDuring(
                position=self.running_position, held=str(body.name.name)
            )
            upward = body.global_transform.to_np()[2, 2]
            tilt = float(np.arccos(np.clip(upward, -1.0, 1.0)))
            self.record.largest_tilts[held_during] = max(
                tilt, self.record.largest_tilts.get(held_during, 0.0)
            )


# %% running a plan


@dataclass(kw_only=True)
class PlanRunner:
    """
    Runs a plan in a scene without collision avoidance, until it ends or stops coming
    closer to its goals.
    """

    tick_limit: int = 6000
    """
    How many ticks a plan may take.
    """

    def run(
        self, *, scene: IntentScene, plan: Sequence, positions: list[int]
    ) -> tuple[RunRecord, Statechart]:
        """
        :param scene: The scene the plan runs in, which is changed by it.
        :param plan: The plan, of no statechart yet.
        :param positions: The position in the full plan of each step of `plan`.
        :return: What happened, and the statechart that ran.
        """
        watcher = RunWatcher(scene=scene, plan=plan, positions=positions)
        executor = StatechartExecutor(
            context=scene.context,
            extensions=[
                MotionControl(
                    qp_controller_config=QPControllerConfig.create_with_fast_simulation_defaults()
                ),
                watcher,
            ],
        )
        statechart = Statechart(context=executor.context)
        still_progressing = StillProgressing(monitored_node=plan)
        statechart.add_nodes(
            nodes=[plan, EndMotion.when_all_true(nodes=[plan]), still_progressing]
        )
        executor.compile(statechart=statechart)
        for _ in range(self.tick_limit):
            executor.tick()
            if (
                statechart.is_ended()
                or still_progressing.observation_state == ObservationStateValue.FALSE
            ):
                break
        if not statechart.is_ended():
            watcher.record.unfinished_position = watcher.running_position
        milk = scene.milk.root
        watcher.record.final_positions[str(milk.name.name)] = (
            milk.global_pose.position.to_np()[:3]
        )
        executor.finish_run()
        return watcher.record, statechart
