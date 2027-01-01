"""
An arm that gives way in a physical simulation: it feels through the torques of its
joints how hard its hand presses, and eases off once it presses too hard.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
from numpy.typing import NDArray

from cramph.executor import StatechartExecutor, TickingExecutorExtension
from semantic_digital_twin.adapters.multi_sim import MujocoSim
from semantic_digital_twin.robots.robot_parts import Arm
from semantic_digital_twin.world_description.connections import ScrewAxisConnection
from semantic_digital_twin.world_description.world_entity import PositionServo

# %% what the hand feels


@dataclass(kw_only=True)
class HandPress:
    """
    What a hand exerts on what it touches, in the world's root frame.
    """

    force: NDArray[np.float64]
    """
    The force, in newtons.
    """

    moment: NDArray[np.float64]
    """
    The moment about the tool frame's origin, in newton metres.
    """

    hand_length: float
    """
    How far apart two contacts on the hand may lie, in metres.
    """

    @property
    def strength(self) -> float:
        """
        How hard the hand at least presses somewhere, in newtons: with the force, or
        with each of two opposing contacts as far apart as they can be.
        """
        return float(
            max(
                np.linalg.norm(self.force),
                np.linalg.norm(self.moment) / self.hand_length,
            )
        )


@dataclass(kw_only=True)
class JointTorqueSense:
    """
    Feels what an arm's hand exerts through the torques of the arm's joints, as a robot
    with a torque sensor in each joint does.

    .. note:: Only slow motion is felt rightly, as the torques accelerating the arm count
        as pressing. A contact nearer the arm's root is felt as a weaker press of the hand.
    """

    arm: Arm
    """
    The arm that feels, its joints driven by position servos.
    """

    simulation: MujocoSim
    """
    The physical simulation the arm moves in, which compensates the robot's gravity.
    """

    smallest_felt_share: float = 0.05
    """
    How strongly the joints must feel a press compared to the press they feel most, for
    it to count: an outstretched arm hardly feels a pull along itself.
    """

    @cached_property
    def joints(self) -> list[ScrewAxisConnection]:
        """
        The arm's joints, from its root to its hand.
        """
        return [
            connection
            for connection in self.arm.connections
            if isinstance(connection, ScrewAxisConnection)
        ]

    @cached_property
    def servos(self) -> list[PositionServo]:
        """
        The servo of each of :attr:`joints`.
        """
        servo_of = {
            degree_of_freedom.id: actuator
            for actuator in self.simulation.world.actuators
            for degree_of_freedom in actuator.dofs
        }
        return [servo_of[joint.raw_dof.id] for joint in self.joints]

    @cached_property
    def hand_length(self) -> float:
        """
        How far the tool frame lies from the last of :attr:`joints`, in metres.
        """
        last_T_tool = self.arm._world.compute_forward_kinematics_np(
            root=self.joints[-1].child, tip=self.arm.end_effector.tool_frame
        )
        return float(np.linalg.norm(last_T_tool[:3, 3]))

    def joint_torques(self) -> NDArray[np.float64]:
        """
        :return: The torque each of :attr:`joints` exerts now, in newton metres.
        """
        return np.array(
            [
                self.simulation.synchronizer.exerted_torque(servo=servo)
                for servo in self.servos
            ]
        )

    def tool_jacobian(self) -> NDArray[np.float64]:
        """
        :return: How the tool frame's origin moves, in the first three rows, and turns,
            in the last three, per unit each of :attr:`joints` moves, in the world's
            root frame.
        """
        tool_position = self.arm.end_effector.tool_frame.global_pose.to_np()[:3, 3]
        columns = []
        for joint in self.joints:
            root_T_connection = (
                joint.parent.global_pose.to_np()
                @ joint.parent_T_connection_expression.to_np()
            )
            turn = (
                root_T_connection @ joint.screw_axis.rotation_per_unit_position.to_np()
            )[:3]
            shift = (
                root_T_connection
                @ joint.screw_axis.translation_per_unit_position.to_np()
            )[:3]
            lever = tool_position - root_T_connection[:3, 3]
            columns.append(np.concatenate([shift + np.cross(turn, lever), turn]))
        return np.column_stack(columns)

    def felt_press(self) -> HandPress:
        """
        :return: The press of the hand that fits the torques of the joints best.
        """
        moment_scale = np.repeat([1.0, self.hand_length], 3)
        scaled_press = (
            np.linalg.pinv(
                self.tool_jacobian().T * moment_scale, rcond=self.smallest_felt_share
            )
            @ self.joint_torques()
        )
        press = scaled_press * moment_scale
        return HandPress(
            force=press[:3], moment=press[3:], hand_length=self.hand_length
        )


# %% giving way


@dataclass(kw_only=True)
class ArmGivingWay(TickingExecutorExtension):
    """
    Eases an arm off before every tick in which its hand presses harder than it may, so
    that every motion gives way to what it runs into, whatever it is commanded to.
    """

    sense: JointTorqueSense
    """
    How the arm feels what its hand presses against.
    """

    largest_press: float
    """
    How hard the hand may press, in newtons.
    """

    hardest_felt_press: float = field(default=0.0, init=False)
    """
    The strongest press felt so far, in newtons.
    """

    eased_ticks: int = field(default=0, init=False)
    """
    How many ticks the arm was eased off in so far.
    """

    @classmethod
    def from_grip(cls, *, arm: Arm, simulation: MujocoSim) -> ArmGivingWay:
        """
        :param arm: An arm with fingers driven by position servos.
        :param simulation: The physical simulation the arm moves in.
        :return: A new extension letting the arm's hand press no harder than one of its
            own fingers can.
        """
        fingers = {finger.raw_dof.id for finger in arm.end_effector.active_connections}
        return cls(
            sense=JointTorqueSense(arm=arm, simulation=simulation),
            largest_press=min(
                servo.gains.torque_limit
                for servo in simulation.world.actuators
                if isinstance(servo, PositionServo)
                and any(
                    degree_of_freedom.id in fingers for degree_of_freedom in servo.dofs
                )
            ),
        )

    def before_tick(self, *, executor: StatechartExecutor) -> None:
        strength = self.sense.felt_press().strength
        self.hardest_felt_press = max(self.hardest_felt_press, strength)
        if strength <= self.largest_press:
            return
        self.eased_ticks += 1
        allowed_share = self.largest_press / strength
        for servo, torque in zip(self.sense.servos, self.sense.joint_torques()):
            self.sense.simulation.synchronizer.ease_position_servo(
                servo=servo, torque=float(allowed_share * torque)
            )
