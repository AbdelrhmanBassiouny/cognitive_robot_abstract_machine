"""
Loads the kitchen of five jobs into this repository's world, compares it with the
simulator, copies the poses back and asks every job's check again.

Needs `semantic_digital_twin` beside the simulator, see the README.

python load_into_world.py <record of a chain> <where to write what was found>
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

# Imported first, since it lets the benchmark run with newer versions of its libraries.
from semantic_digital_twin.adapters.robocasa_dataset.loader import (
    RoboCasaDatasetLoader,
)

import mujoco
import numpy
from scipy.spatial.transform import Rotation
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF

from room import Room
from run_chain import describe_start

# Imported last, since the room says in which folder it is.
from kitchen import OtherKitchen

# %% what is compared


@dataclass(kw_only=True)
class Comparison:
    """
    One state of the kitchen in the simulator and in the world.
    """

    after_jobs: int
    """
    How many jobs were done before.
    """

    bodies: int = 0
    """
    How many bodies the simulator has, without the robot.
    """

    missing_bodies: list[str] = field(default_factory=list)
    """
    Those the world does not have.
    """

    extra_bodies: list[str] = field(default_factory=list)
    """
    Those only the world has.
    """

    worst_distance: dict[str, float] = field(default_factory=dict)
    """
    For the movable things and for the furniture, how far the worst body is off, in
    metres.
    """

    worst_angle: dict[str, float] = field(default_factory=dict)
    """
    The same in degrees.
    """

    furthest_body: str = ""
    """
    The body that is off by most.
    """

    different_shapes: list[str] = field(default_factory=list)
    """
    The bodies that have another number of shapes to collide with.
    """

    worst_mass: float = 0.0
    """
    How far the worst mass is off, in kilograms.
    """

    joints: int = 0
    """
    How many joints the furniture has in the simulator.
    """

    missing_joints: list[str] = field(default_factory=list)
    """
    Those the world does not have.
    """

    worst_position: float = 0.0
    """
    How far the worst joint is off, as a share of its range.
    """

    different_limits: dict[str, list] = field(default_factory=dict)
    """
    By joint, its limits in the simulator and in the world where they differ.
    """

    accepted_before: dict[str, bool] = field(default_factory=dict)
    """
    What each check said in the simulator.
    """

    accepted_after: dict[str, bool] = field(default_factory=dict)
    """
    What each check says after the poses were copied back from the world.
    """

    instruction: str = ""
    """
    The instruction the loader found.
    """

    referenced_fixtures: int = 0
    """
    How many pieces of furniture the jobs refer to were found.
    """

    seconds: float = 0.0
    """
    How long loading took.
    """


# %% loading, comparing and copying back


@dataclass(kw_only=True)
class WorldCheck:
    """
    Compares one kitchen with the world it is loaded into.
    """

    room: Room
    """
    The kitchen in the simulator.
    """

    start: numpy.ndarray
    """
    The state from before the first job.
    """

    loader: RoboCasaDatasetLoader = field(default_factory=RoboCasaDatasetLoader)
    """
    The loader of this repository.
    """

    @property
    def furniture_joints(self) -> list[int]:
        """
        :return: The joints that are neither the robot's nor those of a movable thing.
        """
        model, robot = self.room.model, set(self.room.robot_positions.tolist())
        return [
            joint
            for joint in range(model.njnt)
            if model.jnt_type[joint] != int(mujoco.mjtJoint.mjJNT_FREE)
            and int(model.jnt_qposadr[joint]) not in robot
        ]

    def compare(self, *, state: numpy.ndarray, after_jobs: int) -> Comparison:
        """
        :param state: A state of the simulator.
        :param after_jobs: How many jobs were done before.
        :return: What differs in the world, and what the checks say after copying back.
        """
        self.room.load(state)
        environment = self.room.environment
        result = Comparison(
            after_jobs=after_jobs, accepted_before=environment.accepted()
        )
        began = time.monotonic()
        task = self.loader.load_task_from_environment(environment=environment)
        result.seconds = time.monotonic() - began
        result.instruction = task.instruction
        result.referenced_fixtures = len(task.referenced_fixtures)
        self._compare_bodies_(world=task.world, result=result)
        self._compare_joints_(world=task.world, result=result)
        self.room.load(self.start)
        self._copy_back_(world=task.world)
        result.accepted_after = environment.accepted()
        return result

    def _compare_bodies_(self, *, world: World, result: Comparison) -> None:
        """
        :param world: The world the kitchen was loaded into.
        :param result: Where to write down what differs.
        """
        model, data = self.room.model, self.room.data
        robot = tuple(self.loader.robot_body_name_prefixes)
        there = {body.name.name: body for body in world.bodies}
        things = {int(b) for b in self.room.environment.obj_body_id.values()}
        names = {
            model.body(number).name: number
            for number in range(1, model.nbody)
            if not model.body(model.body_rootid[number]).name.startswith(robot)
            and not model.body(number).name.endswith("_eef_target")
        }
        result.bodies = len(names)
        result.missing_bodies = sorted(set(names) - set(there))
        result.extra_bodies = sorted(set(there) - set(names))
        furthest = -1.0
        for name, number in names.items():
            if name not in there:
                continue
            pose = world.compute_forward_kinematics_np(root=world.root, tip=there[name])
            distance = float(numpy.linalg.norm(pose[:3, 3] - data.xpos[number]))
            turn = Rotation.from_matrix(pose[:3, :3]).inv() * Rotation.from_quat(
                data.xquat[number], scalar_first=True
            )
            solid = (model.geom_bodyid == number) & (model.geom_contype > 0)
            if solid.sum() != len(there[name].collision):
                result.different_shapes.append(name)
            weight = there[name].inertial.mass if there[name].inertial else 0.0
            result.worst_mass = max(
                result.worst_mass, abs(float(weight) - float(model.body_mass[number]))
            )
            kind = "things" if model.body_rootid[number] in things else "furniture"
            result.worst_distance[kind] = max(
                result.worst_distance.get(kind, 0.0), distance
            )
            result.worst_angle[kind] = max(
                result.worst_angle.get(kind, 0.0),
                float(numpy.degrees(turn.magnitude())),
            )
            if distance > furthest:
                furthest, result.furthest_body = distance, name

    def _compare_joints_(self, *, world: World, result: Comparison) -> None:
        """
        :param world: The world the kitchen was loaded into.
        :param result: Where to write down what differs.
        """
        model = self.room.model
        there = {
            connection.name.name: connection
            for connection in world.connections
            if isinstance(connection, ActiveConnection1DOF)
        }
        for joint in self.furniture_joints:
            name = model.joint(joint).name
            result.joints += 1
            if name not in there:
                result.missing_joints.append(name)
                continue
            low, high = (float(value) for value in model.jnt_range[joint])
            size = high - low if high > low else 1.0
            position = float(self.room.data.qpos[model.jnt_qposadr[joint]])
            result.worst_position = max(
                result.worst_position, abs(there[name].position - position) / size
            )
            limits = there[name].dof.limits
            found = [limits.lower.position, limits.upper.position]
            wanted = [low, high] if model.jnt_limited[joint] else [None, None]
            same = all(
                (one is None) == (two is None)
                and (one is None or abs(one - two) <= 0.001 * size)
                for one, two in zip(found, wanted)
            )
            if not same:
                result.different_limits[name] = [wanted, found]

    def _copy_back_(self, *, world: World) -> None:
        """
        Puts every movable thing and every joint of the furniture to where the world has
        it, and lets no time pass.

        :param world: The world.
        """
        model, data, environment = (
            self.room.model,
            self.room.data,
            self.room.environment,
        )
        for name, thing in environment.objects.items():
            pose = world.compute_forward_kinematics_np(
                root=world.root, tip=world.get_body_by_name(name=thing.root_body)
            )
            address = self.room.joint_position[name]
            data.qpos[address : address + 3] = pose[:3, 3]
            data.qpos[address + 3 : address + 7] = Rotation.from_matrix(
                pose[:3, :3]
            ).as_quat(scalar_first=True)
        there = {c.name.name: c for c in world.connections}
        for joint in self.furniture_joints:
            name = model.joint(joint).name
            if name in there:
                data.qpos[model.jnt_qposadr[joint]] = there[name].position
        mujoco.mj_forward(model, data)
        environment.update_state()


if __name__ == "__main__":
    record = json.loads(Path(sys.argv[1]).read_text())
    kitchen = Room(jobs=tuple(record["start"]["jobs"]), seed=record["start"]["seed"])
    opened = json.loads(json.dumps(describe_start(kitchen), default=str))
    if any(
        opened[part] != record["start"][part]
        for part in ("layout", "style", "objects", "furniture")
    ):
        raise OtherKitchen(task=kitchen.task)
    states = [numpy.array(state) for state in record["states"]]
    check = WorldCheck(room=kitchen, start=states[0])
    found = []
    for number, state in enumerate(states):
        found.append(asdict(check.compare(state=state, after_jobs=number)))
        Path(sys.argv[2]).write_text(json.dumps(found, indent=1))
        print(json.dumps(found[-1])[:1500], flush=True)
