"""
Small actions a robot takes only to find out why it failed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from robot import Robot

# %% what a probe returns


@dataclass(kw_only=True)
class CameraComparison:
    """
    What the fixed and the wrist camera say about the same can.
    """

    fixed_camera_sees_can: bool
    """
    Whether the fixed camera reports a can.
    """

    wrist_camera_sees_can: bool
    """
    Whether the wrist camera finds the can below or around that place.
    """

    disagreement: float
    """
    The sideways distance between the two poses in metres, -1 if one is missing.
    """

    nearest_label: str
    """
    What the wrist camera takes the object nearest to the fixed camera's pose for.
    """


@dataclass(kw_only=True)
class LiftTest:
    """
    What a slow small lift with one squeeze shows.
    """

    grip_force: float
    """
    The squeeze it asked for, in newtons.
    """

    opening_after_closing: float
    """
    The opening once the fingers had closed.
    """

    opening_while_holding: float
    """
    The opening after holding still in the air for a second.
    """

    load_while_holding: float
    """
    The load on the wrist over that second.
    """

    @property
    def closed_on_nothing(self) -> bool:
        """
        :return: Whether nothing was between the fingers when they closed.
        """
        return self.opening_after_closing < 0.03

    @property
    def held(self) -> bool:
        """
        :return: Whether something was still between the fingers in the air, with its
            weight on the wrist.
        """
        return self.opening_while_holding > 0.03 and self.load_while_holding > 1.5


# %% probing


@dataclass(kw_only=True)
class Prober:
    """
    Performs probes with a robot.
    """

    robot: Robot
    """
    The robot.
    """

    def compare_cameras(self) -> CameraComparison:
        """
        Looks with the fixed camera, moves above what it reports, and looks with the
        wrist camera, searching around if need be.
        """
        robot = self.robot
        robot.go_to_ready_pose()
        seen = robot.look()
        if seen is None:
            return CameraComparison(
                fixed_camera_sees_can=False,
                wrist_camera_sees_can=False,
                disagreement=-1.0,
                nearest_label="nothing",
            )
        above = np.array([*seen.position[:2], robot.travelling_height])
        robot.move_to(step="probe", target=above)
        near = robot.sensors.look_with_wrist_camera()
        nearest = min(
            near,
            key=lambda found: np.linalg.norm((found.position - seen.position)[:2]),
            default=None,
        )
        robot.believed_object = seen
        robot.believe_wrist_camera()
        found = robot.believed_object is not seen
        return CameraComparison(
            fixed_camera_sees_can=True,
            wrist_camera_sees_can=found,
            disagreement=(
                float(
                    np.linalg.norm((robot.believed_object.position - seen.position)[:2])
                )
                if found
                else -1.0
            ),
            nearest_label=nearest.label if nearest else "nothing",
        )

    def lift_a_little(self, *, grip_force: float) -> LiftTest | None:
        """
        Grasps the can where the wrist camera sees it, lifts it 4 cm slowly, holds it
        still, and puts it back.

        :param grip_force: How hard to squeeze, in newtons.
        :return: What it felt, None if no camera sees the can.
        """
        comparison = self.compare_cameras()
        if not comparison.wrist_camera_sees_can:
            return None
        robot = self.robot
        usual = robot.settings
        robot.adapt(
            grip_force=grip_force, closing_width=0.0, speed=0.1, settling_time=1.0
        )
        above = robot.commanded_position.copy()
        down = above.copy()
        down[2] = max(robot.believed_object.position[2] + robot.grasping_height, 0.845)
        robot.move_to(step="probe", target=down)
        robot.commanded_opening = 0.0
        robot.hold(step="probe", seconds=0.6)
        closed = robot.records[-1].readings[-1].measured_opening
        robot.move_to(step="probe", target=down + np.array([0.0, 0.0, 0.04]))
        held = robot.records[-1].readings[-10:]
        result = LiftTest(
            grip_force=grip_force,
            opening_after_closing=closed,
            opening_while_holding=held[-1].measured_opening,
            load_while_holding=float(np.mean([item.wrist_force[2] for item in held])),
        )
        robot.move_to(step="probe", target=down)
        robot.commanded_opening = 0.08
        robot.hold(step="probe", seconds=0.5)
        robot.settings = usual
        robot.move_to(step="probe", target=above)
        return result
