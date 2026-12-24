"""
The robot arm on both sides: the simulated one, and what the robot believes about itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import mujoco
import numpy as np
from cases import Case

# %% names in the scene files


class Fingertips(StrEnum):
    """
    Names of the arm's parts in ``scenes/arm.xml``.
    """

    SITE = "fingertips"
    HAND = "hand"
    LEFT_PAD = "left_pad"
    RIGHT_PAD = "right_pad"


class StopReason(StrEnum):
    """
    Why a motion ended.
    """

    ARRIVED = "arrived"
    FORCE = "force"


# %% orientations of the hand


@dataclass(kw_only=True, frozen=True)
class HandPose:
    """
    An orientation of the hand and arm joints near it to start searching from.
    """

    rotation: tuple[tuple[float, ...], ...]
    """
    The rotation matrix of the fingertips in the world.
    """

    first_guess: tuple[float, ...]
    """
    Joint positions near it.
    """

    @classmethod
    def pointing_down(cls) -> HandPose:
        """
        :return: Fingers down, closing along the world's y axis.
        """
        return cls(
            rotation=((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0)),
            first_guess=(-3.64, -1.75, 2.17, -1.99, -1.57, -2.07),
        )

    @classmethod
    def pointing_forward(cls) -> HandPose:
        """
        :return: Fingers along the world's x axis, closing along its z axis.
        """
        return cls(
            rotation=((0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0)),
            first_guess=(-3.25, -1.22, 1.74, -0.53, 1.47, -3.14),
        )


# %% the arm


@dataclass(kw_only=True)
class Arm:
    """
    Moves the simulated arm by joint servos, computing the joint goals from a model of its
    own in which the stand never moves and the hand sits where the robot thinks it does.
    """

    scene: Path
    """
    The scene file.
    """

    case: Case
    """
    The case, for the seed of the noise.
    """

    hand_pose: HandPose
    """
    The orientation the hand keeps.
    """

    seconds_per_step: float = 0.01
    """
    The time between two commands to the servos.
    """

    force_noise: float = 0.4
    """
    The noise of the wrist's force sensor in newtons.
    """

    opening_noise: float = 0.0004
    """
    The noise of the measured opening in metres.
    """

    finger_speed: float = 0.12
    """
    How fast the opening changes at most, in metres per second.
    """

    fully_open: float = 0.085
    """
    The largest opening in metres.
    """

    model: mujoco.MjModel = field(init=False)
    """
    The simulated scene.
    """

    data: mujoco.MjData = field(init=False)
    """
    Its state.
    """

    generator: np.random.Generator = field(init=False)
    """
    The source of the sensor noise.
    """

    goal: np.ndarray = field(init=False)
    """
    Where the robot wants its fingertips, in its own belief.
    """

    joint_goal: np.ndarray = field(init=False)
    """
    The joint positions sent to the servos.
    """

    opening_goal: float = field(init=False)
    """
    The opening sent to the hand.
    """

    correction: np.ndarray = field(init=False)
    """
    How far the robot takes its fingers to be from where they were built, in the hand's frame.
    """

    own_model: mujoco.MjModel = field(init=False)
    """
    The arm as the robot believes it is.
    """

    own_data: mujoco.MjData = field(init=False)
    """
    The state of :attr:`own_model`.
    """

    arm_joints: np.ndarray = field(init=False)
    """
    The indices of the arm's six joints, the same for positions and speeds.
    """

    built_hand_position: np.ndarray = field(init=False)
    """
    Where the hand is mounted on its link by design.
    """

    hand_mass: float = field(init=False)
    """
    The mass of the hand and fingers in kilograms, whose weight the force sensor subtracts.
    """

    def __post_init__(self) -> None:
        self.model = mujoco.MjModel.from_xml_path(str(self.scene))
        self.data = mujoco.MjData(self.model)
        self.own_model = mujoco.MjModel.from_xml_path(str(self.scene))
        self.own_data = mujoco.MjData(self.own_model)
        self.generator = np.random.default_rng(self.case.seed)
        self.correction = np.zeros(3)
        self.joint_goal = np.array(self.hand_pose.first_guess)
        self.opening_goal = self.fully_open
        self.built_hand_position = self.own_model.body(Fingertips.HAND).pos.copy()
        self.arm_joints = np.arange(2, 8)
        self.hand_mass = float(self.own_model.body(Fingertips.HAND).subtreemass[0])

    # %% belief about itself

    def solve_joints(self, *, target: np.ndarray, repetitions: int) -> float:
        """
        Moves :attr:`joint_goal` towards the joints that put the fingertips at ``target``.

        :param target: A position in the world.
        :param repetitions: How many improvement steps to take.
        :return: The position error left, in metres.
        """
        site = self.own_model.site(Fingertips.SITE).id
        rotation = np.array(self.hand_pose.rotation)
        jacobian = np.zeros((6, self.own_model.nv))
        for _ in range(repetitions):
            self.own_data.qpos[self.arm_joints] = self.joint_goal
            mujoco.mj_kinematics(self.own_model, self.own_data)
            mujoco.mj_comPos(self.own_model, self.own_data)
            mujoco.mj_jacSite(
                self.own_model, self.own_data, jacobian[:3], jacobian[3:], site
            )
            current = self.own_data.site_xmat[site].reshape(3, 3)
            twist = rotation @ current.T
            turn = 0.5 * np.array(
                [
                    twist[2, 1] - twist[1, 2],
                    twist[0, 2] - twist[2, 0],
                    twist[1, 0] - twist[0, 1],
                ]
            )
            error = np.concatenate([target - self.own_data.site_xpos[site], turn])
            reduced = jacobian[:, self.arm_joints]
            self.joint_goal = self.joint_goal + reduced.T @ np.linalg.solve(
                reduced @ reduced.T + 1e-6 * np.eye(6), error
            )
        return float(np.linalg.norm(error[:3]))

    def believe_hand_correction(self, *, correction: np.ndarray) -> None:
        """
        :param correction: The new value of :attr:`correction`.
        """
        self.correction = correction
        self.own_model.body(Fingertips.HAND).pos = (
            self.built_hand_position + self.hand_mount_rotation @ correction
        )

    @property
    def hand_mount_rotation(self) -> np.ndarray:
        """
        :return: The rotation from the hand's frame to that of the link it is mounted on.
        """
        matrix = np.zeros(9)
        mujoco.mju_quat2Mat(matrix, self.own_model.body(Fingertips.HAND).quat)
        return matrix.reshape(3, 3)

    def displace_hand(self, *, offset: np.ndarray) -> None:
        """
        Bends the simulated hand sideways, which the robot does not notice.

        :param offset: The displacement in the hand's frame.
        """
        self.model.body(Fingertips.HAND).pos = (
            self.built_hand_position + self.hand_mount_rotation @ offset
        )

    # %% starting and time

    def place_arm(self, *, target: np.ndarray) -> None:
        """
        Puts the simulated arm at rest with its fingertips at ``target``, for the start.

        :param target: A position in the world.
        """
        self.solve_joints(target=target, repetitions=200)
        self.goal = target.copy()
        self.data.qpos[self.arm_joints] = self.joint_goal
        self.data.ctrl[:6] = self.joint_goal
        self.data.ctrl[6] = 0.0
        mujoco.mj_forward(self.model, self.data)

    def step(self) -> None:
        """
        Sends the goals to the servos and lets one step pass.
        """
        self.data.ctrl[:6] = self.joint_goal
        closing = (self.fully_open - self.opening_goal) / 2
        change = self.finger_speed / 2 * self.seconds_per_step
        current = float(self.data.ctrl[6])
        self.data.ctrl[6] = current + max(-change, min(change, closing - current))
        for _ in range(round(self.seconds_per_step / self.model.opt.timestep)):
            mujoco.mj_step(self.model, self.data)
            self.watch()

    def watch(self) -> None:
        """
        Is called after every physics step, for what happens in the world meanwhile.
        """

    def stand_idle(self, *, seconds: float) -> None:
        """
        Lets time pass while nothing moves: the first second is simulated, for the rest only
        the clock advances.

        :param seconds: How long.
        """
        self.wait(seconds=1.0)
        self.data.time += seconds - 1.0

    def wait(self, *, seconds: float) -> None:
        """
        :param seconds: How long to hold still.
        """
        for _ in range(round(seconds / self.seconds_per_step)):
            self.step()

    # %% sensing

    def read_force(self) -> np.ndarray:
        """
        :return: The force of the world on the hand, in the world's frame, noisy.
        """
        measured = np.array(self.hand_pose.rotation) @ self.data.sensordata[:3]
        weight = np.array([0.0, 0.0, 9.81 * self.hand_mass])
        noise = self.generator.normal(0, self.force_noise, 3)
        return measured * -1.0 - weight * -1.0 + noise

    def read_opening(self) -> float:
        """
        :return: The distance between the pads in metres, noisy.
        """
        closing = float(self.data.qpos[8] + self.data.qpos[9])
        return self.fully_open - closing + self.generator.normal(0, self.opening_noise)

    # %% acting

    def set_grip_force(self, *, newtons: float) -> None:
        """
        :param newtons: The force each finger presses with at most.
        """
        self.model.actuator_forcerange[6] = (-2 * newtons, 2 * newtons)

    def move_to(
        self,
        *,
        target: np.ndarray,
        speed: float,
        force_limit: float = np.inf,
        force_direction: np.ndarray | None = None,
    ) -> StopReason:
        """
        Moves the fingertips along a straight line, stopping early at too high a force.

        :param target: Where to, in the robot's belief.
        :param speed: The highest speed in metres per second.
        :param force_limit: The force in newtons it stops at.
        :param force_direction: The direction the force is measured in, None for its size.
        :return: Why it ended.
        """
        start = self.goal.copy()
        distance = float(np.linalg.norm(target - start))
        steps = max(int(np.ceil(1.6 * distance / speed / self.seconds_per_step)), 1)
        recent = np.zeros(3)
        for index in range(1, steps + 1):
            phase = index / steps
            blend = self.blend(phase=phase)
            self.goal = start + blend * (target - start)
            self.solve_joints(target=self.goal, repetitions=1)
            self.step()
            force = self.read_force()
            recent = 0.7 * recent + 0.3 * force
            size = (
                float(np.linalg.norm(recent))
                if force_direction is None
                else float(recent @ force_direction)
            )
            if size > force_limit:
                return StopReason.FORCE
        return StopReason.ARRIVED

    @staticmethod
    def blend(*, phase: float) -> float:
        """
        :param phase: The share of the time that has passed.
        :return: The share of the way, speeding up and slowing down over 3/8 of the time.
        """
        ramp = 0.375
        top = 1 / (1 - ramp)
        if phase < ramp:
            return top * phase**2 / (2 * ramp)
        if phase > 1 - ramp:
            return 1 - top * (1 - phase) ** 2 / (2 * ramp)
        return top * (phase - ramp / 2)
