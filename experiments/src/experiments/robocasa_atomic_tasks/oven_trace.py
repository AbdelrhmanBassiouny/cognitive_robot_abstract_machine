"""
How the oven and the robot moved, and what they touched, while a job was done, read from
the physical simulation itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import mujoco
import numpy as np

from experiments.robocasa_atomic_tasks.physics_watch import PhysicsWatch
from semantic_digital_twin.robots.robot_parts import AbstractRobot, Arm
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF
from semantic_digital_twin.world_description.world_entity import Body

# %% the trace


@dataclass(kw_only=True)
class OvenTrace:
    """
    Moments of a job, one entry of every list for each moment.
    """

    times: list[float] = field(default_factory=list)
    """
    The time in the simulation, in seconds.
    """

    door_positions: list[float] = field(default_factory=list)
    """
    The position of the door's joint, in radians.
    """

    rack_positions: list[float] = field(default_factory=list)
    """
    The position of the rack's joint, in metres.
    """

    torso_positions: list[float] = field(default_factory=list)
    """
    How far the robot's torso is raised, in metres.
    """

    base_positions: list[list[float]] = field(default_factory=list)
    """
    Where the robot's base stands on the floor, in metres.
    """

    tool_positions: list[list[float]] = field(default_factory=list)
    """
    Where the palm of the robot's gripper is, in metres.
    """

    touches: list[list[str]] = field(default_factory=list)
    """
    Which body of the robot pressed which body of the kitchen, and with how many
    newtons.
    """


# %% recording it


@dataclass(kw_only=True)
class OvenTraceRecorder(PhysicsWatch):
    """
    Records an :class:`OvenTrace` of a physical simulation.
    """

    door_joint: ActiveConnection1DOF
    """
    The joint of the oven's door.
    """

    rack_joint: ActiveConnection1DOF
    """
    The joint of the oven's rack.
    """

    robot: AbstractRobot
    """
    The robot that does the job.
    """

    arm: Arm
    """
    The arm it does the job with.
    """

    interval: float = 0.1
    """
    How much time passes in the simulation between two moments, in seconds.
    """

    noticeable_force: float = 1.0
    """
    From how many newtons on a touch is recorded.
    """

    trace: OvenTrace = field(init=False, default_factory=OvenTrace)
    """
    The moments recorded.
    """

    def take_in_step(self, *, model: mujoco.MjModel, data: mujoco.MjData) -> None:
        trace = self.trace
        if trace.times and data.time - trace.times[-1] < self.interval:
            return
        [torso_joint] = self.robot.mobile_base.torso.active_connections
        trace.times.append(round(float(data.time), 3))
        for positions, joint in (
            (trace.door_positions, self.door_joint),
            (trace.rack_positions, self.rack_joint),
            (trace.torso_positions, torso_joint),
        ):
            name = self.element_name(entity=joint)
            positions.append(round(float(data.joint(name).qpos[0]), 4))
        base = data.body(self.element_name(entity=self.robot.root))
        palm = data.body(self.element_name(entity=self.arm.end_effector.root))
        trace.base_positions.append(base.xpos[:2].round(3).tolist())
        trace.tool_positions.append(palm.xpos.round(3).tolist())
        trace.touches.append(self.touches_now(model=model, data=data))

    def element_name(self, *, entity: ActiveConnection1DOF | Body) -> str:
        """
        :param entity: A joint or a body of the world.
        :return: Its name in the physical simulation.
        """
        return self.simulation.synchronizer.element_names.element_name(entity=entity)

    def touches_now(self, *, model: mujoco.MjModel, data: mujoco.MjData) -> list[str]:
        """
        :param model: The model simulated.
        :param data: The state it is in.
        :return: The touches between the robot and the kitchen, as :class:`OvenTrace`
            words them.
        """
        robot_names = {
            self.element_name(entity=body) for body in self.robot.bodies_with_collision
        }
        forces: dict[tuple[str, str], float] = {}
        force = np.zeros(6)
        for index in range(data.ncon):
            names = [
                model.body(model.geom_bodyid[geom]).name
                for geom in data.contact.geom[index]
            ]
            names.sort(key=lambda name: name not in robot_names)
            if [name in robot_names for name in names] != [True, False]:
                continue
            mujoco.mj_contactForce(model, data, index, force)
            pair = (names[0], names[1])
            forces[pair] = forces.get(pair, 0.0) + abs(float(force[0]))
        return [
            f"{robot_body} on {other} {newtons:.0f} N"
            for (robot_body, other), newtons in forces.items()
            if newtons >= self.noticeable_force
        ]
