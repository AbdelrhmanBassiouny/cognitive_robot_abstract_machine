"""
The robot's sensors: noisy and delayed views of the real world, the only things the
robot's side reads from it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from faults import FaultKind
from real_world import Detection, Reading, RealWorld

# %% sensors


@dataclass(kw_only=True)
class RobotSensors:
    """
    Turns the true state of a world into what a robot would be told.
    """

    world: RealWorld
    """
    The real world.
    """

    fixed_camera_noise: float = 0.002
    """
    The standard deviation of one look of the fixed camera, in metres.
    """

    wrist_camera_noise: float = 0.002
    """
    The standard deviation of one look of the wrist camera, in metres.
    """

    wrist_camera_radius: float = 0.09
    """
    How far to the side of the hand the wrist camera sees, in metres.
    """

    missed_look_probability: float = 0.05
    """
    How often the fixed camera reports nothing although the object is there.
    """

    force_noise: float = 0.3
    """
    The standard deviation of the wrist force, in newtons.
    """

    delay_steps: int = 2
    """
    How many control steps a reading of joints and forces arrives late.
    """

    force_offset: np.ndarray = field(default_factory=lambda: np.zeros(3), init=False)
    """
    The wrist force read with an empty hand.
    """

    # %% cameras

    def look_with_fixed_camera(self) -> Detection | None:
        """
        :return: The pose the fixed camera reports for the can, None if it sees none.
        """
        world = self.world
        confused = world.setting.fault_of_kind(kind=FaultKind.CONFUSED_OBJECT)
        biased = world.setting.fault_of_kind(kind=FaultKind.BIASED_POSE)
        label = ("Bread", "Milk")[confused.variant % 2] if confused else "Can"
        if world.generator.random() < self.missed_look_probability:
            return None
        if label == "Can" and world.removed:
            return None
        position = world.true_position(label=label)
        position += world.generator.normal(0, self.fixed_camera_noise, size=3)
        position[:2] += world.detector_calibration_error
        if biased:
            position[:2] += biased.planar_direction * biased.scaled(
                weakest=0.03, strongest=0.06
            )
        return Detection(
            label="Can",
            position=position,
            long_axis=self._noisy_axis(axis=world.true_long_axis(label=label)),
        )

    def look_with_wrist_camera(self) -> list[Detection]:
        """
        The camera is mounted on the hand, so its poses do not depend on where the robot
        takes its fingertips to be.

        :return: Every object below the hand, with its right name.
        """
        world = self.world
        hand = world.true_fingertip_position
        seen = []
        for label in ("Can", "Milk", "Bread", "Cereal"):
            position = world.true_position(label=label)
            if np.linalg.norm(position[:2] - hand[:2]) > self.wrist_camera_radius:
                continue
            noise = world.generator.normal(0, self.wrist_camera_noise, size=3)
            seen.append(
                Detection(
                    label=label,
                    position=position + noise,
                    long_axis=self._noisy_axis(axis=world.true_long_axis(label=label)),
                )
            )
        return seen

    def _noisy_axis(self, *, axis: np.ndarray) -> np.ndarray:
        """
        :return: ``axis`` turned by a few degrees.
        """
        noisy = axis + self.world.generator.normal(0, 0.05, size=3)
        return noisy / np.linalg.norm(noisy)

    # %% joints and forces

    def raw_wrist_force(self) -> np.ndarray:
        """
        :return: The noisy force the arm puts on the hand, in the world frame.
        """
        world = self.world
        site = world.data.site("gripper0_right_ft_frame")
        address = world.model.sensor("gripper0_right_force_ee").adr[0]
        force = site.xmat.reshape(3, 3) @ world.data.sensordata[address : address + 3]
        return force + world.generator.normal(0, self.force_noise, size=3)

    def zero_wrist_force(self) -> None:
        """
        Takes the present wrist force for that of an empty hand.
        """
        self.force_offset = np.mean([self.raw_wrist_force() for _ in range(20)], axis=0)

    def read(
        self,
        *,
        commanded_position: np.ndarray,
        commanded_opening: float,
        tool_offset_error: np.ndarray,
    ) -> Reading:
        """
        :param commanded_position: Where the robot told its fingertips to be.
        :param commanded_opening: The opening it asked for.
        :param tool_offset_error: How far off its tool offset is.
        :return: The reading that arrives now, which was taken :attr:`delay_steps` ago.
        """
        world = self.world
        fingers = [
            world.data.joint(f"gripper0_right_finger_joint{index}").qpos[0]
            for index in (1, 2)
        ]
        world.pending_readings.append(
            Reading(
                time=world.elapsed_steps / world.control_frequency,
                commanded_position=commanded_position.copy(),
                measured_position=world.true_fingertip_position
                + tool_offset_error
                + world.generator.normal(0, 0.0005, size=3),
                commanded_opening=commanded_opening,
                measured_opening=float(
                    fingers[0] - fingers[1] + world.generator.normal(0, 0.0003)
                ),
                wrist_force=self.raw_wrist_force() - self.force_offset,
                joint_torques=np.array(
                    [
                        world.data.actuator(f"robot0_torq_j{joint}").force[0]
                        for joint in range(1, 8)
                    ]
                )
                + world.generator.normal(0, 0.2, size=7),
            )
        )
        if len(world.pending_readings) <= self.delay_steps:
            return world.pending_readings[0]
        return world.pending_readings.pop(0)
