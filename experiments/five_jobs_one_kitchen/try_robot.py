"""
A small trial of the benchmark's own robot: can a simple script grasp the things of the
five jobs from above and lift them? The base is set down in front of the thing, not driven.

python try_robot.py <seed> <file for the record>
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import mujoco
import numpy
from scipy.spatial.transform import Rotation

from jobs import all_jobs
from names import SharedName
from room import Room
from signs import Rules

# %% what came of it


@dataclass(kw_only=True)
class GraspRecord:
    """
    One try to lift one thing.
    """

    thing: str
    """
    The thing.
    """

    result: str
    """
    What came of it.
    """

    width: float
    """
    Its smallest width seen from above, in metres. The gripper opens 8 cm.
    """

    lifted: float = 0.0
    """
    How much higher it is afterwards, in metres.
    """

    missed: float = 0.0
    """
    How far the gripper was from where it should close, in metres.
    """

    changes: list[str] = ()
    """
    Other things that were moved or damaged meanwhile.
    """

    seconds: float = 0.0
    """
    How long it took to compute.
    """


# %% the robot


@dataclass(kw_only=True)
class RobotRoom(Room):
    """
    The kitchen with the robot in it.
    """

    def _park_robot_(self, *, away: float = 0.0) -> None:
        super()._park_robot_(away=away)

    def set_base(self, *, spot: numpy.ndarray, towards: numpy.ndarray) -> None:
        """
        Sets the robot down, without driving.

        :param spot: Where its base comes to.
        :param towards: What it faces.
        """
        names = ("forward", "side", "yaw")
        joints = [self.model.joint(f"mobilebase0_joint_mobile_{name}") for name in names]
        addresses = [int(joint.qposadr[0]) for joint in joints]
        self.data.qpos[addresses] = 0
        mujoco.mj_kinematics(self.model, self.data)
        body = self.data.body("mobilebase0_base")
        origin, facing = body.xpos.copy(), body.xmat.reshape(3, 3).copy()
        axes = numpy.array([self.data.xaxis[joint.id][:2] for joint in joints[:2]]).T
        self.data.qpos[addresses[:2]] = numpy.linalg.solve(axes, (spot - origin)[:2])
        direction = towards - spot
        yaw = numpy.arctan2(direction[1], direction[0])
        yaw -= numpy.arctan2(facing[1, 0], facing[0, 0])
        self.data.qpos[addresses[2]] = numpy.arctan2(numpy.sin(yaw), numpy.cos(yaw))
        self.data.qvel[:] = 0
        mujoco.mj_forward(self.model, self.data)

    def robot_touches(self) -> int:
        """
        :return: How many contacts the robot has with anything but itself and the floor.
        """
        count = 0
        for pair in self.data.contact.geom:
            names = [
                self.model.body(self.model.geom_bodyid[geom]).name for geom in pair
            ]
            robot = [n.startswith(("robot0", "gripper0", "mobilebase0")) for n in names]
            count += robot[0] != robot[1]
        return count

    def stand_in_front(self, *, thing: str) -> bool:
        """
        :param thing: What to stand in front of.
        :return: Whether there is a place where the robot touches nothing.
        """
        state = self.save()
        target = self.pose(thing)[0]
        for reach in (0.6, 0.7, 0.8):
            for angle in numpy.arange(16) * numpy.pi / 8:
                aside = reach * numpy.array([numpy.cos(angle), numpy.sin(angle), 0])
                self._restore_(state)
                if not self.is_open_floor(target + aside):
                    continue
                self.set_base(spot=target + aside, towards=target)
                if not self.robot_touches():
                    return True
        self._restore_(state)
        return False

    def move_gripper(
        self,
        *,
        goal: numpy.ndarray,
        turn: Rotation,
        closed: bool,
        steps: int = 60,
    ) -> float:
        """
        Moves the gripper with the benchmark's own arm controller.

        :param goal: Where the point between the fingers shall come to.
        :param turn: How it shall be turned.
        :param closed: Whether the fingers close.
        :param steps: For how many steps of 50 ms at most.
        :return: How far from the goal it is in the end.
        """
        robot = self.environment.robots[0]
        site = robot.eef_site_id["right"]
        away = numpy.inf
        for _ in range(steps):
            base = self.data.body("mobilebase0_base").xmat.reshape(3, 3)
            pull = goal - self.data.site_xpos[site]
            now = Rotation.from_matrix(self.data.site_xmat[site].reshape(3, 3))
            twist = (turn * now.inv()).as_rotvec()
            away = float(numpy.linalg.norm(pull))
            action = robot.create_action_vector(
                {
                    "right": numpy.concatenate(
                        [
                            numpy.clip(base.T @ pull / 0.05, -1, 1),
                            numpy.clip(base.T @ twist / 0.5, -1, 1),
                        ]
                    ),
                    "right_gripper": numpy.array([1.0 if closed else -1.0]),
                }
            )
            self.environment.step(action)
            if away < 0.008 and numpy.linalg.norm(twist) < 0.08 and not closed:
                break
        return away

    def try_grasp(self, *, thing: str, open_width: float = 0.075) -> GraspRecord:
        """
        :param thing: What to lift.
        :param open_width: What fits between the fingers; a wider thing is taken at its
            rim.
        :return: What came of it.
        """
        started = time.time()
        address = self.joint_position[thing]
        body = self.environment.obj_body_id[thing]
        points = numpy.concatenate(
            [
                self.data.geom_xpos[geom]
                + self.model.mesh_vert[
                    self.model.mesh_vertadr[mesh] : self.model.mesh_vertadr[mesh]
                    + self.model.mesh_vertnum[mesh]
                ]
                @ self.data.geom_xmat[geom].reshape(3, 3).T
                for geom in range(self.model.ngeom)
                if self.model.geom_bodyid[geom] == body
                and self.model.geom_contype[geom]
                and (mesh := self.model.geom_dataid[geom]) >= 0
            ]
        )
        angles = numpy.arange(0, 180, 10)
        axes = [Rotation.from_euler("z", a, degrees=True).apply([1, 0, 0]) for a in angles]
        widths = [float(numpy.ptp(points @ axis)) for axis in axes]
        across, width = axes[int(numpy.argmin(widths))], min(widths)
        if not self.stand_in_front(thing=thing):
            return GraspRecord(thing=thing, result="no place to stand", width=width)
        low, high = points.min(axis=0), points.max(axis=0)
        middle = (low + high) / 2
        goal = numpy.array([*middle[:2], max(low[2] + 0.012, high[2] - 0.035)])
        if width > open_width:
            towards = self.data.body("mobilebase0_base").xpos - middle
            across = numpy.array([*towards[:2], 0]) / numpy.linalg.norm(towards[:2])
            goal[:2] += across[:2] * (float((points @ across).max()) - middle @ across)
            goal[2] = high[2] - 0.02
        site = self.environment.robots[0].eef_site_id["right"]
        now = self.data.site_xmat[site].reshape(3, 3)
        across = across if now[:, 1] @ across > 0 else -across
        down = numpy.array([0.0, 0.0, -1.0])
        turn = Rotation.from_matrix(
            numpy.stack([numpy.cross(across, down), across, down], axis=1)
        )
        before = self.snapshot()
        self.recorder.reset()
        up = numpy.array([0, 0, 0.12])
        self.move_gripper(goal=goal + up, turn=turn, closed=False, steps=120)
        missed = self.move_gripper(goal=goal, turn=turn, closed=False)
        self.move_gripper(goal=goal, turn=turn, closed=True, steps=15)
        height = float(self.data.qpos[address + 2])
        self.move_gripper(goal=goal + up, turn=turn, closed=True, steps=50)
        lifted = float(self.data.qpos[address + 2]) - height
        changes = Rules().unwanted_changes(
            before=before, after=self.snapshot(), asked_for={thing}
        )
        return GraspRecord(
            thing=thing,
            result="lifted" if lifted > 0.05 else "not lifted",
            width=width,
            lifted=lifted,
            missed=missed,
            changes=[f"{change.thing} {change.sign}" for change in changes],
            seconds=time.time() - started,
        )


if __name__ == "__main__":
    number, file = int(sys.argv[1]), Path(sys.argv[2])
    room = RobotRoom(jobs=tuple(all_jobs()), seed=number)
    start = room.save()
    records = []
    for job in all_jobs().values():
        own = {SharedName(n).own for n in room.names if SharedName(n).job == job.task}
        for step in job.steps_for(own):
            room.load(start)
            name = SharedName.join(job=job.task, name=step.thing)
            records.append(asdict(room.try_grasp(thing=name)))
            print(records[-1], flush=True)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"seed": number, "grasps": records}, indent=1))
