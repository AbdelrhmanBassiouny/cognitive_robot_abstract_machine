"""
What both tasks share: the cameras, the reference post, damage, and going back to an
earlier moment.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from copy import deepcopy
from dataclasses import dataclass, field

import mujoco
import numpy as np
from actions import Action, Probe, Repair, Report, Symptom
from cases import Source
from robot import Arm, Fingertips

# %% how a try is done


@dataclass(kw_only=True, frozen=True)
class Manner:
    """
    How the robot does one try, as its repairs set it.
    """

    repairs: frozenset[Repair]
    """
    The repairs of the try.
    """

    travel_speed: float = 0.5
    """
    The speed through free space, in metres per second.
    """

    approach_speed: float = 0.06
    """
    The speed of the last part of the way to the object, in metres per second.
    """

    slow_factor: float = 0.2
    """
    What both speeds are multiplied with when moving slowly.
    """

    @property
    def pace(self) -> float:
        """
        :return: The factor on all speeds.
        """
        return self.slow_factor if Repair.MOVE_SLOWLY in self.repairs else 1.0


# %% a moment to return to


@dataclass(kw_only=True)
class Checkpoint:
    """
    Everything that changes during a case.
    """

    physics: np.ndarray
    """
    The full state of the physics.
    """

    grip_force_range: np.ndarray
    """
    The force range of the hand's drive.
    """

    joint_ranges: np.ndarray
    """
    The ranges of all joints; that of the drawer changes when its latch opens.
    """

    memory: dict[str, object]
    """
    The changing fields of the run by name.
    """


# %% a run


@dataclass(kw_only=True)
class TaskRun(Arm, ABC):
    """
    One case being worked on.
    """

    camera_noise: float = 0.002
    """
    The noise of the fixed camera in metres; its everyday shift is drawn with the same size.
    """

    wrist_camera_noise: float = 0.0012
    """
    The noise of the camera on the wrist in metres; its everyday shift is as large.
    """

    touch_noise: float = 0.001
    """
    The error of measuring the fingers at the reference post, in metres.
    """

    seconds_per_look: float = 2.0
    """
    The time to take and read one camera picture.
    """

    seconds_at_post: float = 15.0
    """
    The time to touch the reference post from three sides.
    """

    damage_smoothing: float = 0.02
    """
    The time in seconds over which forces are averaged before they count as damaging.
    """

    camera_shift: np.ndarray = field(init=False)
    """
    How far the fixed camera's reports are off, in metres.
    """

    wrist_camera_shift: np.ndarray = field(init=False)
    """
    How far the wrist camera's reports are off, in metres.
    """

    hand_offset: np.ndarray = field(init=False)
    """
    How far the fingers are from where they were built, in the hand's frame.
    """

    measured_hand_offset: np.ndarray | None = field(init=False)
    """
    What touching the reference post gave, None before.
    """

    damaged: bool = field(init=False)
    """
    Whether something was broken or spilled.
    """

    solved: bool = field(init=False)
    """
    Whether the task was done when it was last judged.
    """

    force_on_object: float = field(init=False)
    """
    The averaged force of the robot on the object, in newtons.
    """

    peak_force: float = field(init=False)
    """
    The highest :attr:`force_on_object` so far.
    """

    actions_done: int = field(init=False)
    """
    How many actions were performed, which selects their noise.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        generator = np.random.default_rng([self.case.seed, 1])
        self.camera_shift = generator.normal(0, self.camera_noise, 3)
        self.wrist_camera_shift = generator.normal(0, self.wrist_camera_noise, 3)
        self.hand_offset = np.array([*generator.normal(0, self.touch_noise, 2), 0.0])
        self.measured_hand_offset = None
        self.damaged = False
        self.solved = False
        self.force_on_object = 0.0
        self.peak_force = 0.0
        self.actions_done = 0
        self.set_up_scene(generator=generator)
        self.displace_hand(offset=self.hand_offset)
        self.place_arm(target=self.home)
        self.wait(seconds=0.3)

    # %% what a task defines

    @property
    @abstractmethod
    def home(self) -> np.ndarray:
        """
        :return: Where the fingertips rest between actions.
        """

    @property
    @abstractmethod
    def post(self) -> np.ndarray:
        """
        :return: Where the reference post stands.
        """

    @abstractmethod
    def set_up_scene(self, *, generator: np.random.Generator) -> None:
        """
        Puts the objects in place and makes wrong what is wrong in this case.

        :param generator: The source of the case's chance.
        """

    @abstractmethod
    def object_position(self) -> np.ndarray:
        """
        :return: The true position of what the robot is to grasp.
        """

    @abstractmethod
    def try_task(self, *, manner: Manner, report: Report) -> Symptom:
        """
        Does the task once, writing what it measures into ``report``.

        :param manner: How to do it.
        :param report: The report of the try.
        :return: How it ended.
        """

    @abstractmethod
    def probe(self, *, chosen: Probe) -> dict[str, float]:
        """
        Performs a test that only this task has.

        :param chosen: The test.
        :return: What it measured.
        """

    @abstractmethod
    def judge_solved(self) -> bool:
        """
        :return: Whether the true state is what the task asks for.
        """

    @abstractmethod
    def move_near(self, *, seen: np.ndarray, manner: Manner) -> None:
        """
        Moves to where the wrist camera sees the object from close by.

        :param seen: Where the object was seen.
        :param manner: How to move.
        """

    # %% cameras and the post

    def look(self) -> np.ndarray:
        """
        :return: The object's position as the fixed camera reports it.
        """
        self.wait(seconds=self.seconds_per_look)
        noise = self.generator.normal(0, self.camera_noise, 3)
        return self.object_position() + self.camera_shift + self.reflection() + noise

    def look_closer(self) -> np.ndarray:
        """
        :return: The object's position as the camera on the wrist reports it.
        """
        self.wait(seconds=self.seconds_per_look)
        noise = self.generator.normal(0, self.wrist_camera_noise, 3)
        return (
            self.object_position() + self.wrist_camera_shift + self.reflection() + noise
        )

    def reflection(self) -> np.ndarray:
        """
        :return: How far beside its true place every camera sees the object.
        """
        return np.zeros(3)

    def find_object(self, *, manner: Manner, report: Report) -> np.ndarray:
        """
        :param manner: Whether to look closer.
        :param report: Gets what was seen.
        :return: The position the robot goes for.
        """
        seen = self.look()
        report.measurements |= {
            f"fixed_camera_{axis}_mm": float(value * 1000)
            for axis, value in zip("xyz", seen)
        }
        if Repair.LOOK_CLOSER in manner.repairs:
            self.move_near(seen=seen, manner=manner)
            seen = self.look_closer()
            report.measurements |= {
                f"wrist_camera_{axis}_mm": float(value * 1000)
                for axis, value in zip("xyz", seen)
            }
        return seen

    def touch_post(self, *, manner: Manner) -> np.ndarray:
        """
        Measures the fingers at the reference post.

        :param manner: How to move.
        :return: How far they are from where they were built, in the hand's frame.
        """
        speed = manner.travel_speed * manner.pace
        self.move_to(target=self.post, speed=speed)
        self.stand_idle(seconds=self.seconds_at_post)
        noise = np.array([*self.generator.normal(0, self.touch_noise, 2), 0.0])
        self.measured_hand_offset = self.hand_offset + noise
        self.move_to(target=self.home, speed=speed)
        return self.measured_hand_offset

    def recalibrate(self, *, manner: Manner) -> None:
        """
        Corrects where the robot takes its fingers to be, touching the post if it was not
        touched before.

        :param manner: How to move.
        """
        if self.measured_hand_offset is None:
            self.touch_post(manner=manner)
        if np.any(self.correction != self.measured_hand_offset):
            self.believe_hand_correction(correction=self.measured_hand_offset)
            tips = self.goal.copy()
            self.goal = tips + np.array(self.hand_pose.rotation) @ self.correction
            self.move_to(target=self.home, speed=manner.travel_speed * manner.pace)

    # %% performing

    def perform(self, *, action: Action) -> Report:
        """
        Performs a try or a test and judges where it leaves the task.

        :param action: The action; not a stop.
        :return: What the robot perceived.
        """
        self.actions_done += 1
        self.generator = np.random.default_rng([self.case.seed, 2, self.actions_done])
        self.peak_force = 0.0
        begin = self.data.time
        report = Report(action=action.label)
        manner = Manner(repairs=action.repairs or frozenset())
        if action.test is None:
            if Repair.RECALIBRATE_HAND in manner.repairs:
                self.recalibrate(manner=manner)
            report.symptom = self.try_task(manner=manner, report=report)
        elif action.test is Probe.COMPARE_CAMERAS:
            seen = self.look()
            self.move_near(seen=seen, manner=manner)
            closer = self.look_closer()
            self.go_home(manner=manner)
            report.measurements["cameras_apart_mm"] = float(
                1000 * np.linalg.norm(seen - closer)
            )
        elif action.test is Probe.TOUCH_POST:
            offset = self.touch_post(manner=manner)
            report.measurements["fingers_off_mm"] = float(1000 * np.linalg.norm(offset))
        else:
            report.measurements |= self.probe(chosen=action.test)
        self.wait(seconds=0.5)
        self.solved = not self.damaged and self.judge_solved()
        report.solved = self.solved
        report.damaged = self.damaged
        report.seconds = float(self.data.time - begin)
        return report

    def go_home(self, *, manner: Manner) -> None:
        """
        :param manner: How to move.
        """
        self.move_to(target=self.home, speed=manner.travel_speed * manner.pace)

    # %% damage

    def watch(self) -> None:
        touching = self.find_touching()
        force = self.measure_contact_force(indices=touching) if touching else 0.0
        share = self.model.opt.timestep / self.damage_smoothing
        self.force_on_object += share * (force - self.force_on_object)
        self.peak_force = max(self.peak_force, self.force_on_object)
        if self.force_on_object > self.case.damage_limit:
            self.damaged = True

    def find_touching(self) -> list[int]:
        """
        :return: The indices of the contacts between the robot and the object.
        """
        return [
            index
            for index, (first, second) in enumerate(self.data.contact.geom.tolist())
            if (self.is_robot[first] and self.is_fragile[second])
            or (self.is_robot[second] and self.is_fragile[first])
        ]

    @abstractmethod
    def measure_contact_force(self, *, indices: list[int]) -> float:
        """
        :param indices: The contacts between the robot and the object.
        :return: The force on the object that can damage it, in newtons.
        """

    is_robot: list[bool] = field(init=False)
    """
    For every shape of the scene, whether it belongs to the robot.
    """

    is_fragile: list[bool] = field(init=False)
    """
    For every shape of the scene, whether it belongs to what the robot can damage.
    """

    def mark_shapes(self, *, fragile_body: str) -> None:
        """
        Fills :attr:`is_robot` and :attr:`is_fragile`.

        :param fragile_body: The body that can be damaged.
        """
        bodies = self.model.geom_bodyid
        self.is_robot = self.model.body_rootid[bodies] == self.model.body("base").id
        self.is_fragile = bodies == self.model.body(fragile_body).id
        self.is_robot = self.is_robot.tolist()
        self.is_fragile = self.is_fragile.tolist()

    @property
    def robot_touches_object(self) -> bool:
        """
        :return: Whether the robot is in contact with the object.
        """
        return bool(self.find_touching())

    # %% returning to an earlier moment

    @property
    def changing_fields(self) -> tuple[str, ...]:
        """
        :return: The names of the fields that change during a case.
        """
        return (
            "goal",
            "joint_goal",
            "opening_goal",
            "correction",
            "measured_hand_offset",
            "damaged",
            "solved",
            "force_on_object",
            "peak_force",
            "actions_done",
        )

    def save(self) -> Checkpoint:
        """
        :return: This moment, for :meth:`return_to`.
        """
        kind = mujoco.mjtState.mjSTATE_INTEGRATION
        physics = np.zeros(mujoco.mj_stateSize(self.model, kind))
        mujoco.mj_getState(self.model, self.data, physics, kind)
        return Checkpoint(
            physics=physics,
            grip_force_range=self.model.actuator_forcerange.copy(),
            joint_ranges=self.model.jnt_range.copy(),
            memory={name: deepcopy(vars(self)[name]) for name in self.changing_fields},
        )

    def return_to(self, *, checkpoint: Checkpoint) -> None:
        """
        :param checkpoint: What :meth:`save` returned.
        """
        self.model.actuator_forcerange[:] = checkpoint.grip_force_range
        self.model.jnt_range[:] = checkpoint.joint_ranges
        kind = mujoco.mjtState.mjSTATE_INTEGRATION
        mujoco.mj_setState(self.model, self.data, checkpoint.physics, kind)
        mujoco.mj_forward(self.model, self.data)
        mujoco.mj_setState(self.model, self.data, checkpoint.physics, kind)
        vars(self).update(deepcopy(checkpoint.memory))
        self.believe_hand_correction(correction=self.correction)

    def apply_common_problems(
        self,
        *,
        camera_shift: tuple[float, float],
        hand_offset: tuple[float, float],
        shift_axes: tuple[int, int],
        generator: np.random.Generator,
        everyday_friction: tuple[float, float],
        slippery_friction: tuple[float, float],
    ) -> None:
        """
        Makes wrong what can be wrong in both tasks.

        :param camera_shift: The smallest and largest shift of the fixed camera in metres.
        :param hand_offset: The smallest and largest displacement of the fingers in metres.
        :param shift_axes: The two world axes in whose plane the camera is shifted.
        :param generator: The source of the case's chance.
        :param everyday_friction: The range of friction between fingers and object.
        :param slippery_friction: The range from slightly slippery to very slippery.
        """
        friction = generator.uniform(*everyday_friction)
        camera = self.case.find_problem(source=Source.CAMERA_OFF)
        if camera is not None:
            size = camera.scaled(weakest=camera_shift[0], strongest=camera_shift[1])
            self.camera_shift[shift_axes[0]] += size * np.cos(camera.direction)
            self.camera_shift[shift_axes[1]] += size * np.sin(camera.direction)
        hand = self.case.find_problem(source=Source.HAND_OFF)
        if hand is not None:
            size = hand.scaled(weakest=hand_offset[0], strongest=hand_offset[1])
            self.hand_offset[0] += size * np.cos(hand.direction)
            self.hand_offset[1] += size * np.sin(hand.direction)
        slippery = self.case.find_problem(source=Source.SLIPPERY)
        if slippery is not None:
            friction = slippery.scaled(
                weakest=slippery_friction[0], strongest=slippery_friction[1]
            )
        for pad in (Fingertips.LEFT_PAD, Fingertips.RIGHT_PAD):
            self.model.geom(pad).friction[0] = friction
