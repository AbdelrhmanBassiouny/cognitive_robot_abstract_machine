"""
Opening a drawer that does not open.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import mujoco
import numpy as np
from actions import Probe, Repair, Report, Symptom
from cases import Source
from robot import StopReason
from task_run import Manner, TaskRun

# %% the run


@dataclass(kw_only=True)
class DrawerRun(TaskRun):
    """
    A case of the drawer task.
    """

    usual_grip_force: float = 40.0
    """
    The force of each finger on the handle in newtons.
    """

    hard_grip_force: float = 120.0
    """
    The force of each finger when squeezing harder.
    """

    usual_pull: float = 30.0
    """
    The pull in newtons at which the robot gives up.
    """

    hard_pull: float = 110.0
    """
    That pull when pulling harder.
    """

    push: float = 40.0
    """
    The force in newtons of pushing first.
    """

    approach_opening: float = 0.045
    """
    How far the hand is open on the way to the handle, in metres.
    """

    depth: float = 0.015
    """
    How far the fingertips reach beyond the middle of the handle, in metres.
    """

    touch_limit: float = 15.0
    """
    The force in newtons at which the way to the handle is broken off.
    """

    asked_opening: float = 0.2
    """
    How far the drawer has to stay open, in metres.
    """

    pulled_opening: float = 0.27
    """
    How far the robot pulls it, in metres.
    """

    latch_release: float = 0.004
    """
    How far the drawer has to be pushed in to open its latch, in metres.
    """

    is_latched: bool = field(init=False)
    """
    Whether the push latch holds the drawer.
    """

    closing_spring: float = field(init=False, default=0.0)
    """
    The force in newtons of a spring that pulls the drawer shut.
    """

    drawer_position: int = field(init=False)
    """
    Where the drawer's position is among all positions of the scene.
    """

    # %% scene

    @property
    def home(self) -> np.ndarray:
        return np.array([0.62, 0.1, 0.4])

    @property
    def post(self) -> np.ndarray:
        return np.array([0.7, -0.3, 0.45])

    @property
    def changing_fields(self) -> tuple[str, ...]:
        return super().changing_fields + ("is_latched",)

    def set_up_scene(self, *, generator: np.random.Generator) -> None:
        self.is_latched = False
        self.apply_common_problems(
            camera_shift=(0.016, 0.045),
            hand_offset=(0.014, 0.03),
            shift_axes=(2, 0),
            generator=generator,
            everyday_friction=(0.5, 0.7),
            slippery_friction=(0.14, 0.07),
        )
        drawer = self.model.joint("drawer").id
        friction = generator.uniform(7.0, 14.0)
        stuck = self.case.find_problem(source=Source.STUCK)
        if stuck is not None:
            friction = stuck.scaled(weakest=35.0, strongest=85.0)
        self.model.dof_frictionloss[self.model.jnt_dofadr[drawer]] = friction
        self.model.jnt_range[drawer] = (-0.0005, 0.35)
        if self.case.find_problem(source=Source.LATCHED) is not None:
            self.is_latched = True
            self.model.jnt_range[drawer] = (-0.006, 0.0008)
        if self.case.find_problem(source=Source.LOCKED) is not None:
            self.model.jnt_range[drawer] = (-0.002, 0.002)
        spring = self.case.find_problem(source=Source.CLOSES_ITSELF)
        if spring is not None:
            self.closing_spring = friction + spring.scaled(weakest=3.0, strongest=12.0)
        mujoco.mj_setConst(self.model, self.data)
        self.data.qpos[:] = self.model.qpos0
        stool = self.case.find_problem(source=Source.STOOL_IN_THE_WAY)
        if stool is not None:
            gap = stool.scaled(weakest=0.09, strongest=0.02)
            self.data.joint("stool").qpos[:3] = [0.89 - gap, 0.1, -0.0095]
        self.mark_shapes(fragile_body="drawer")
        self.drawer_position = int(self.model.jnt_qposadr[drawer])

    def object_position(self) -> np.ndarray:
        return self.data.geom("handle").xpos.copy()

    @property
    def true_opening(self) -> float:
        """
        :return: How far the drawer is really open, in metres.
        """
        return float(self.data.joint("drawer").qpos[0])

    # %% what happens in the world meanwhile

    def measure_contact_force(self, *, indices: list[int]) -> float:
        total = np.zeros(3)
        wrench = np.zeros(6)
        for index in indices:
            mujoco.mj_contactForce(self.model, self.data, index, wrench)
            contact = self.data.contact[index]
            sign = 1.0 if self.is_robot[contact.geom[0]] else -1.0
            total += sign * contact.frame.reshape(3, 3).T @ wrench[:3]
        return float(np.linalg.norm(total))

    def watch(self) -> None:
        super().watch()
        opening = float(self.data.qpos[self.drawer_position])
        if self.is_latched and opening < -self.latch_release:
            self.is_latched = False
            self.model.jnt_range[self.model.joint("drawer").id] = (-0.006, 0.35)
        if self.closing_spring:
            self.data.joint("drawer").qfrc_applied[0] = (
                -self.closing_spring if opening > 0.002 else 0.0
            )

    def judge_solved(self) -> bool:
        return bool(
            self.true_opening > self.asked_opening
            and abs(self.data.joint("drawer").qvel[0]) < 0.005
            and not self.robot_touches_object
        )

    # %% the task

    def move_near(self, *, seen: np.ndarray, manner: Manner) -> None:
        near = seen + np.array([-0.16, 0.0, 0.0])
        self.move_to(target=near, speed=manner.travel_speed * manner.pace)

    def grasp(
        self, *, seen: np.ndarray, manner: Manner, report: Report
    ) -> Symptom | None:
        """
        Goes to the handle and closes the fingers.

        :param seen: Where the handle was seen.
        :param manner: How to do it.
        :param report: Gets what was measured.
        :return: How it failed, None if something is between the fingers.
        """
        self.move_near(seen=seen, manner=manner)
        self.opening_goal = self.approach_opening
        self.wait(seconds=0.5)
        hard = manner.repairs & {Repair.SQUEEZE_HARDER, Repair.PULL_HARDER}
        self.set_grip_force(
            newtons=self.hard_grip_force if hard else self.usual_grip_force
        )
        stop = self.move_to(
            target=seen + np.array([self.depth, 0.0, 0.0]),
            speed=manner.approach_speed,
            force_limit=self.touch_limit,
        )
        if stop is StopReason.FORCE:
            report.measurements["way_left_when_touched_mm"] = float(
                1000 * (seen[0] + self.depth - self.goal[0])
            )
            return Symptom.TOUCHED_ON_THE_WAY
        self.opening_goal = 0.0
        self.wait(seconds=0.8)
        opening = self.read_opening()
        report.measurements["opening_after_closing_mm"] = opening * 1000
        return Symptom.CLOSED_ON_NOTHING if opening < 0.009 else None

    def let_go(self, *, manner: Manner) -> None:
        """
        Opens the hand, backs off and goes home.

        :param manner: How to move.
        """
        self.opening_goal = self.approach_opening
        self.wait(seconds=0.6)
        back = self.goal + np.array([-0.1, 0.0, 0.0])
        self.move_to(target=back, speed=manner.approach_speed)
        self.opening_goal = self.fully_open
        self.go_home(manner=manner)

    def try_task(self, *, manner: Manner, report: Report) -> Symptom:
        seen = self.find_object(manner=manner, report=report)
        symptom = self.grasp(seen=seen, manner=manner, report=report)
        if symptom is None:
            symptom = self.pull(manner=manner, report=report)
        self.let_go(manner=manner)
        self.wait(seconds=1.0)
        after = self.look()
        report.measurements["handle_moved_mm"] = float(1000 * (seen[0] - after[0]))
        return symptom

    def pull(self, *, manner: Manner, report: Report) -> Symptom:
        """
        Pulls the held handle.

        :param manner: How to do it.
        :param report: Gets what was measured.
        :return: How it ended.
        """
        begin = self.goal.copy()
        if Repair.PUSH_FIRST in manner.repairs:
            self.push_in(force=self.push)
            report.measurements["pushed_in_mm"] = float(
                1000 * (self.goal[0] - begin[0])
            )
        limit = (
            self.hard_pull if Repair.PULL_HARDER in manner.repairs else self.usual_pull
        )
        target = begin.copy()
        target[0] = 0.95 - self.pulled_opening + self.depth
        target[0] = min(target[0], begin[0] - 0.01)
        stop = self.move_to(
            target=target,
            speed=0.08,
            force_limit=limit,
            force_direction=np.array([1.0, 0.0, 0.0]),
        )
        moved = float(begin[0] - self.goal[0])
        opening = self.read_opening()
        report.measurements["hand_moved_mm"] = 1000 * moved
        report.measurements["opening_after_pulling_mm"] = opening * 1000
        if opening < 0.009:
            return Symptom.LOST_GRIP
        if stop is StopReason.ARRIVED:
            return Symptom.PUT_DOWN
        return Symptom.DID_NOT_MOVE if moved < 0.012 else Symptom.STOPPED_HALFWAY

    def push_in(self, *, force: float) -> None:
        """
        Pushes the held handle in for at most 12 mm.

        :param force: The force in newtons to stop at.
        """
        self.move_to(
            target=self.goal + np.array([0.012, 0.0, 0.0]),
            speed=0.02,
            force_limit=force,
            force_direction=np.array([-1.0, 0.0, 0.0]),
        )

    # %% tests

    def probe(self, *, chosen: Probe) -> dict[str, float]:
        manner = Manner(repairs=frozenset({Repair.LOOK_CLOSER}))
        report = Report(action="")
        seen = self.find_object(manner=manner, report=report)
        symptom = self.grasp(seen=seen, manner=manner, report=report)
        found = {"handle_was_between_fingers": float(symptom is None)}
        if symptom is None:
            begin = self.goal[0]
            self.push_in(force=self.usual_pull)
            found["moved_in_mm"] = float(1000 * (self.goal[0] - begin))
            turning_point = self.goal[0]
            self.move_to(
                target=self.goal + np.array([-0.03, 0.0, 0.0]),
                speed=0.02,
                force_limit=self.usual_pull,
                force_direction=np.array([1.0, 0.0, 0.0]),
            )
            found["moved_out_mm"] = float(1000 * (turning_point - self.goal[0]))
            found["handle_still_between_fingers"] = float(self.read_opening() > 0.009)
        self.let_go(manner=Manner(repairs=frozenset()))
        return found
