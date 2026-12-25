"""
The shared kitchen in physics: moves things by a guiding force, records what everything
goes through, and saves and restores the whole state.

The robot stands outside the room and does nothing. A thing is not gripped: a force of
limited size pulls it along a path, and everything it touches is pushed for real.
Runs in the simulator's Python environment, see the README.
"""

from __future__ import annotations

import zlib
from collections import deque
from dataclasses import dataclass, field

import mujoco
import numpy
import robosuite
from robocasa.models.objects.kitchen_objects import OBJ_CATEGORIES
from robosuite.controllers import load_composite_controller_config
from scipy.spatial.transform import Rotation, Slerp

from jobs import Put, PutBeside, all_jobs, renamed
from kitchen import Kitchen, NoRoom
from names import SharedName
from shared_kitchen import shared_kitchen_class
from signs import Loads, Pose, Snapshot

# %% recording


@dataclass(kw_only=True)
class Recorder:
    """
    Watches every movable thing at every step of the physics.
    """

    thing_of_geom: numpy.ndarray
    """
    For every shape the number of the thing it belongs to, -1 for anything fixed.
    """

    names: list[str]
    """
    The things by number.
    """

    window: int = 5
    """
    Over how many steps of 2 ms the force is averaged.
    """

    loads: list[Loads] = field(init=False)
    """
    What each thing went through since the last reset.
    """

    put_together: numpy.ndarray = field(init=False)
    """
    Which things were put into one another on purpose. The simulator's shapes of nested
    bowls wedge and then press with hundreds of newtons at rest, so the force between such
    a pair is not counted.
    """

    def __post_init__(self) -> None:
        """
        Starts with nothing recorded.
        """
        self.put_together = numpy.zeros((len(self.names) + 1,) * 2, dtype=bool)
        self.reset()

    def reset(self) -> None:
        """
        Forgets everything recorded.
        """
        count = len(self.names)
        self.loads = [Loads() for _ in range(count)]
        self.left_support_at = numpy.full(count, numpy.nan)
        self.recent = deque(maxlen=self.window)

    def watch(
        self,
        *,
        data: mujoco.MjData,
        heights: numpy.ndarray,
        held: int | None,
    ) -> None:
        """
        Takes in one step of the physics.

        :param data: The simulator's state.
        :param heights: How high each thing is.
        :param held: The number of the thing that is being guided, which cannot fall.
        """
        count = len(self.names)
        force = numpy.zeros(count + 1)
        touched = numpy.zeros(count + 1, dtype=bool)
        if data.ncon:
            things = self.thing_of_geom[data.contact.geom]
            address = data.contact.efc_address
            normal = numpy.where(address >= 0, data.efc_force[address], 0.0)
            active = (things[:, 0] != things[:, 1]) & (address >= 0)
            counted = active & ~self.put_together[things[:, 0], things[:, 1]]
            for side in (0, 1):
                numpy.add.at(force, things[counted, side], numpy.abs(normal[counted]))
                touched[things[active, side]] = True
        self.recent.append(force[:count])
        mean = numpy.mean(self.recent, axis=0) * len(self.recent) / self.window
        for index in range(count):
            load = self.loads[index]
            load.force = max(load.force, float(mean[index]))
            if touched[index] or index == held:
                start = self.left_support_at[index]
                if not numpy.isnan(start):
                    load.fall = max(load.fall, float(start - heights[index]))
                self.left_support_at[index] = numpy.nan
            elif numpy.isnan(self.left_support_at[index]):
                self.left_support_at[index] = heights[index]


# %% the room


@dataclass(kw_only=True)
class Room(Kitchen):
    """
    One kitchen that holds several jobs.
    """

    jobs: tuple[str, ...]
    """
    The benchmark's classes. The room is built for them in this order.
    """

    task: str = ""
    """
    The class of the shared kitchen, made from the jobs.
    """

    def __post_init__(self) -> None:
        """
        Opens the kitchen, takes the robot out and lets everything come to rest.
        """
        room_class = shared_kitchen_class(self.jobs)
        self.task = room_class.__name__
        self.environment = robosuite.make(
            env_name=self.task,
            robots="PandaOmron",
            controller_configs=load_composite_controller_config(
                controller=None, robot="PandaOmron"
            ),
            has_renderer=False,
            has_offscreen_renderer=False,
            use_camera_obs=False,
            ignore_done=True,
            seed=self.seed,
            layout_and_style_ids=[(number, number) for number in range(1, 61)],
            translucent_robot=False,
            obj_registries=("objaverse", "lightwheel", "aigen"),
        )
        self.environment.reset()
        self.model = self.environment.sim.model._model
        self.data = self.environment.sim.data._data
        self.random = numpy.random.default_rng(self.seed)
        self._index_things_()
        self._park_robot_()
        self.settle(seconds=2.0)
        self.recorder.reset()
        self.start_positions = self.data.qpos.copy()
        self.start_poses = {name: self.pose(name) for name in self.environment.objects}

    def _index_things_(self) -> None:
        """
        Looks up once where each thing is in the simulator's arrays.
        """
        self.names = list(self.environment.objects)
        self.joint_position, self.joint_speed = {}, {}
        for name, thing in self.environment.objects.items():
            joint = self.model.joint(thing.joints[0]).id
            self.joint_position[name] = int(self.model.jnt_qposadr[joint])
            self.joint_speed[name] = int(self.model.jnt_dofadr[joint])
        roots = {
            int(self.environment.obj_body_id[name]): index
            for index, name in enumerate(self.names)
        }
        thing_of_geom = numpy.full(self.model.ngeom, -1)
        for geom in range(self.model.ngeom):
            root = int(self.model.body_rootid[self.model.geom_bodyid[geom]])
            thing_of_geom[geom] = roots.get(root, -1)
        self.recorder = Recorder(thing_of_geom=thing_of_geom, names=self.names)
        # The simulator's rays pass through a shape that is fully transparent.
        solid = self.model.geom_contype > 0
        self.model.geom_rgba[solid, 3] = numpy.maximum(
            self.model.geom_rgba[solid, 3], 0.01
        )
        self.heights_at = numpy.array([self.joint_position[n] + 2 for n in self.names])
        self.held = None

    def _park_robot_(self, *, away: float = 30.0) -> None:
        """
        Puts the robot out of the room and keeps every joint of it where it is.

        :param away: How far outside, in metres.
        """
        joints = [
            joint
            for joint in range(self.model.njnt)
            if self.model.joint(joint).name.startswith(
                ("robot0", "mobilebase0", "gripper0")
            )
        ]
        self.robot_positions = numpy.array([self.model.jnt_qposadr[j] for j in joints])
        self.robot_speeds = numpy.array([self.model.jnt_dofadr[j] for j in joints])
        for name in (
            "mobilebase0_joint_mobile_forward",
            "mobilebase0_joint_mobile_side",
        ):
            self.data.qpos[self.model.joint(name).qposadr[0]] = away
        self.robot_at = self.data.qpos[self.robot_positions].copy()
        self.data.ctrl[:] = 0
        mujoco.mj_forward(self.model, self.data)

    @property
    def standing(self) -> set[str]:
        """
        :return: The things that are meant to stand upright, by the benchmark's own kinds.
        """
        upright = {
            "receptacle",
            "drink",
            "condiment",
            "spice",
            "packaged_food",
            "decoration",
        }
        found = set()
        for config in self.environment.object_cfgs:
            kinds = OBJ_CATEGORIES[config["info"]["cat"]].values()
            if any(upright & set(kind.types) for kind in kinds):
                found.add(str(config["name"]))
        return found

    def draw_anew(self, *, job: str, lot: int) -> None:
        """
        Starts the lots for the spots anew, so that a job done in two different states
        draws the same numbers.

        :param job: The job to be done.
        :param lot: Which of several tries this is.
        """
        number = zlib.crc32(f"{self.seed} {job} {lot}".encode())
        self.random = numpy.random.default_rng(number)

    def share_in_sight(self, *, point: numpy.ndarray, eye: numpy.ndarray) -> float:
        """
        :param point: A point.
        :param eye: From where to look at it.
        :return: Which share of the way there is free of walls and furniture.
        """
        geom = numpy.array([-1], dtype=numpy.int32)
        shown = numpy.array([1, 1, 0, 0, 0, 0], dtype=numpy.uint8)
        share = mujoco.mj_ray(
            self.model, self.data, eye, point - eye, shown, 1, -1, geom
        )
        blocked = 0 <= share < 1 and self.recorder.thing_of_geom[geom[0]] < 0
        return float(share) if blocked else 1.0

    # %% time

    def step(self) -> None:
        """
        Lets one step of the physics pass.
        """
        mujoco.mj_step(self.model, self.data)
        self.data.qpos[self.robot_positions] = self.robot_at
        self.data.qvel[self.robot_speeds] = 0
        self.recorder.watch(
            data=self.data, heights=self.data.qpos[self.heights_at], held=self.held
        )

    def settle(self, *, seconds: float) -> None:
        for _ in range(round(seconds / self.model.opt.timestep)):
            self.step()
        mujoco.mj_forward(self.model, self.data)
        self.environment.update_state()

    # %% states

    def save(self) -> numpy.ndarray:
        """
        :return: The whole state of the physics.
        """
        kind = mujoco.mjtState.mjSTATE_INTEGRATION
        state = numpy.zeros(mujoco.mj_stateSize(self.model, kind))
        mujoco.mj_getState(self.model, self.data, state, kind)
        return state

    def load(self, state: numpy.ndarray) -> None:
        """
        :param state: What :meth:`save` returned.
        """
        kind = mujoco.mjtState.mjSTATE_INTEGRATION
        mujoco.mj_setState(self.model, self.data, state, kind)
        mujoco.mj_forward(self.model, self.data)
        self.environment.update_state()
        self.recorder.reset()

    def put_back(self, *, names: set[str], start: numpy.ndarray) -> None:
        """
        Puts some things and furniture back to where they were at the start and leaves
        everything else as it is.

        :param names: Things, or joints of the furniture.
        :param start: The fresh start, as :meth:`save` returned it.
        """
        now = self.save()
        self.load(start)
        fresh = self.data.qpos.copy()
        self.load(now)
        for name in names - set(self.names):
            address = self.model.joint(name).qposadr[0]
            self.data.qpos[address] = fresh[address]
        for name in names & set(self.names):
            address, speed = self.joint_position[name], self.joint_speed[name]
            self.data.qpos[address : address + 7] = fresh[address : address + 7]
            self.data.qvel[speed : speed + 6] = 0
        mujoco.mj_forward(self.model, self.data)
        self.settle(seconds=0.5)

    def snapshot(self) -> Snapshot:
        """
        :return: Where everything is now.
        """
        things = {}
        for name in self.names:
            position, turn = self.pose(name)
            things[name] = Pose(
                position=tuple(float(value) for value in position),
                quaternion=tuple(float(v) for v in turn.as_quat(scalar_first=True)),
                bottom=float(self.shape_box(name)[0][2]),
            )
        return Snapshot(
            things=things, openings=self._openings_(), resting_on=self._resting_on_()
        )

    def _openings_(self) -> dict[str, float]:
        """
        :return: Every joint that is neither the robot's nor a thing's, as a share of its
            range. A joint without limits counts half a turn or half a metre as its range.
        """
        free = mujoco.mjtJoint.mjJNT_FREE
        robot = set(self.robot_positions.tolist())
        openings = {}
        for joint in range(self.model.njnt):
            address = int(self.model.jnt_qposadr[joint])
            if self.model.jnt_type[joint] == free or address in robot:
                continue
            low, high = self.model.jnt_range[joint]
            slides = self.model.jnt_type[joint] == mujoco.mjtJoint.mjJNT_SLIDE
            size = high - low if high > low else (0.5 if slides else numpy.pi)
            openings[self.model.joint(joint).name] = float(
                self.data.qpos[address] / size
            )
        return openings

    def _resting_on_(self) -> dict[str, list[str]]:
        """
        :return: By thing, the things it touches whose lowest point is lower than its own.
        """
        bottoms = {name: self.shape_box(name)[0][2] for name in self.names}
        found: dict[str, set[str]] = {name: set() for name in self.names}
        for pair in self.recorder.thing_of_geom[self.data.contact.geom]:
            if pair.min() >= 0 and pair[0] != pair[1]:
                one, two = (self.names[index] for index in pair)
                upper, lower = (one, two) if bottoms[one] > bottoms[two] else (two, one)
                found[upper].add(lower)
        return {name: sorted(lower) for name, lower in found.items() if lower}

    # %% carrying

    def load_on(self, thing: str) -> list[str]:
        """
        :param thing: A thing.
        :return: Everything that lies on or in it, also on top of one another.
        """
        resting = self._resting_on_()
        found: list[str] = []
        queue = [thing]
        while queue:
            lower = queue.pop()
            above = [n for n, on in resting.items() if lower in on and n not in found]
            found += [name for name in above if name != thing]
            queue += above
        return found

    def touches(self, *, thing: str, but: list[str]) -> int:
        """
        :param thing: A thing.
        :param but: Things that do not count.
        :return: How many contacts it has with anything else where everything is now.
        """
        own = self.names.index(thing)
        ignored = [self.names.index(name) for name in but]
        pairs = self.recorder.thing_of_geom[self.data.contact.geom]
        deep = self.data.contact.dist < -0.001
        mine = (pairs == own).any(axis=1) & ~numpy.isin(pairs, ignored).any(axis=1)
        return int((mine & deep & (pairs[:, 0] != pairs[:, 1])).sum())

    def find_way_out(
        self,
        *,
        thing: str,
        spot: numpy.ndarray,
        turn: Rotation,
        load: list[str],
        heights: tuple[float, ...] = (0.03, 0.08, 0.15, 0.22, 0.30, 0.40),
        reaches: tuple[float, ...] = (0.45, 0.7, 1.0),
        stride: float = 0.03,
    ) -> list[numpy.ndarray]:
        """
        Looks for a way up and then sideways to where a robot could stand, on which the
        thing touches as little as possible.

        :param thing: The thing.
        :param spot: Where it stands or shall stand.
        :param turn: How it is turned there.
        :param load: What lies on it.
        :param heights: How far to lift it.
        :param reaches: How far to go sideways.
        :param stride: How far apart the places are that are looked at, in metres.
        :return: The spot, the point above it and the point outside.
        """
        address = self.joint_position[thing]
        state = self.save()
        best, fewest = None, numpy.inf
        for lift in heights:
            top = spot + numpy.array([0, 0, lift])
            up = self._count_touches_(
                address=address,
                thing=thing,
                turn=turn,
                load=load,
                stride=stride,
                start=spot + numpy.array([0, 0, 0.012]),
                end=top,
            )
            for angle in numpy.arange(8) * numpy.pi / 4:
                direction = numpy.array([numpy.cos(angle), numpy.sin(angle), 0.0])
                ends = [top + reach * direction for reach in reaches]
                end = next((e for e in ends if self.is_open_floor(e)), None)
                if end is None:
                    continue
                count = up + self._count_touches_(
                    address=address,
                    thing=thing,
                    turn=turn,
                    load=load,
                    stride=stride,
                    start=top,
                    end=end,
                    most=fewest - up,
                )
                if count < fewest:
                    best, fewest = [spot, top, end], count
            if fewest == 0:
                break
        self._restore_(state)
        if best is None:
            raise NoRoom(step=Put(thing=thing, onto="a way out"))
        self.way_touches = int(fewest)
        return best

    def _count_touches_(
        self,
        *,
        address: int,
        thing: str,
        turn: Rotation,
        load: list[str],
        start: numpy.ndarray,
        end: numpy.ndarray,
        stride: float,
        most: float = numpy.inf,
    ) -> int:
        """
        :param address: Where the thing's position is in the simulator.
        :param thing: The thing.
        :param turn: How it is turned.
        :param load: What lies on it.
        :param start: Where the way begins.
        :param end: Where it ends.
        :param stride: How far apart the places are that are looked at, in metres.
        :param most: Stop counting here.
        :return: At how many places on the way it would be inside something.
        """
        count = 0
        number = max(2, int(numpy.linalg.norm(end - start) / stride) + 1)
        self.data.qpos[address + 3 : address + 7] = turn.as_quat(scalar_first=True)
        for share in numpy.linspace(0, 1, number):
            self.data.qpos[address : address + 3] = start + share * (end - start)
            mujoco.mj_kinematics(self.model, self.data)
            mujoco.mj_collision(self.model, self.data)
            count += self.touches(thing=thing, but=load) > 0
            if count >= most:
                break
        return count

    def is_open_floor(self, point: numpy.ndarray) -> bool:
        """
        :param point: A point in the room.
        :return: Whether there is nothing but floor below it.
        """
        hit = self._look_down_(spot=point[:2], top=point[2], half=numpy.zeros(2))
        return hit is not None and abs(hit.height) < 0.05

    def _restore_(self, state: numpy.ndarray) -> None:
        """
        :param state: What :meth:`save` returned; what was recorded is kept.
        """
        kind = mujoco.mjtState.mjSTATE_INTEGRATION
        mujoco.mj_setState(self.model, self.data, state, kind)
        mujoco.mj_forward(self.model, self.data)

    def guide(
        self,
        *,
        thing: str,
        targets: list[numpy.ndarray],
        turn: Rotation,
        speed: float = 0.25,
        push: float = 20.0,
        load_weight: float = 0.0,
        until_supported: bool = False,
    ) -> None:
        """
        Pulls a thing along a path by a force of limited size.

        :param thing: The thing.
        :param targets: The points to pass.
        :param turn: How it shall be turned at the end.
        :param speed: How fast, in metres a second.
        :param push: The greatest force beside the one that holds its weight, in newtons.
        :param load_weight: The weight of what lies on it, in newtons.
        :param until_supported: Whether to stop as soon as something else carries it.
        """
        dof = self.joint_speed[thing]
        address = self.joint_position[thing]
        mass = float(self.model.body_subtreemass[self.environment.obj_body_id[thing]])
        self.held = self.names.index(thing)
        step = self.model.opt.timestep
        start_turn = Rotation.from_quat(
            self.data.qpos[address + 3 : address + 7], scalar_first=True
        )
        lengths = [
            float(numpy.linalg.norm(end - start))
            for start, end in zip(targets, targets[1:])
        ]
        total = max(sum(lengths), 1e-6)
        # A thing lags behind a moving goal by this much even when nothing holds it.
        lag = 2 * speed / numpy.sqrt(900.0) if until_supported else 0.0
        slerp = Slerp([0, 1], Rotation.concatenate([start_turn, turn]))
        done = 0.0
        for start, end, length in zip(targets, targets[1:], lengths):
            number = max(1, round(length / speed / step))
            for index in range(number + (0 if until_supported else 50)):
                share = min(1.0, (index + 1) / number)
                goal = start + share * (end - start)
                self._pull_(
                    dof=dof,
                    address=address,
                    goal=goal,
                    mass=mass,
                    push=push,
                    turn=slerp(min(1.0, (done + share * length) / total)),
                    load_weight=load_weight,
                )
                self.step()
                if (
                    until_supported
                    and share > 0.2
                    and self.data.qpos[address + 2] - goal[2] > lag + 0.006
                ):
                    break
            done += length
        self.data.qfrc_applied[dof : dof + 6] = 0
        self.held = None

    def _pull_(
        self,
        *,
        dof: int,
        address: int,
        goal: numpy.ndarray,
        turn: Rotation,
        mass: float,
        push: float,
        load_weight: float,
        stiffness: float = 900.0,
    ) -> None:
        """
        Sets the force and the torque of one step.

        :param dof: Where the thing's speed is in the simulator.
        :param address: Where its position is.
        :param goal: Where it shall be.
        :param turn: How it shall be turned.
        :param mass: Its mass, in kilograms.
        :param push: The greatest force beside the one that holds its weight, in newtons.
        :param load_weight: The weight of what lies on it, in newtons.
        :param stiffness: How strongly it is pulled to the goal, in 1/s².
        """
        data = self.data
        damping = 2 * numpy.sqrt(stiffness)
        now = Rotation.from_quat(
            data.qpos[address + 3 : address + 7], scalar_first=True
        )
        pull = stiffness * (goal - data.qpos[address : address + 3])
        pull -= damping * data.qvel[dof : dof + 3]
        size = numpy.linalg.norm(pull)
        pull *= min(1.0, push / mass / max(size, 1e-9))
        twist = stiffness * (now.inv() * turn).as_rotvec()
        twist -= damping * data.qvel[dof + 3 : dof + 6]
        size = numpy.linalg.norm(twist)
        twist *= min(1.0, 400.0 / max(size, 1e-9))
        whole = numpy.zeros((self.model.nv, self.model.nv))
        mujoco.mj_fullM(self.model, whole, data.qM)
        block = whole[dof : dof + 6, dof : dof + 6]
        wrench = block @ numpy.concatenate([pull, twist])
        wrench += data.qfrc_bias[dof : dof + 6]
        wrench[2] += load_weight
        data.qfrc_applied[dof : dof + 6] = wrench

    # %% doing a job

    def do_job(self, job: str) -> list[dict]:
        """
        Does every step of a job, whatever comes of it.

        :param job: The benchmark's class.
        :return: What was tried, step by step.
        """
        own = {
            SharedName(name).own for name in self.names if SharedName(name).job == job
        }
        tried = []
        for step in all_jobs()[job].steps_for(own):
            shared = renamed(step=step, job=job)
            row = {"thing": shared.thing, "onto": shared.onto, "problem": None}
            try:
                row |= self.carry(shared)
            except NoRoom as problem:
                row["problem"] = str(problem)
            tried.append(row)
        self.settle(seconds=1.0)
        return tried

    def carry(self, step: Put) -> dict:
        """
        Lifts a thing out, brings it to its target and lets go.

        :param step: What to put where.
        :return: Where it was put, and how many places on the way were not free.
        """
        thing = step.thing
        here, turn = self.pose(thing)
        load = self.load_on(thing)
        self._expect_together_(step)
        spot, turn_there = self.find_spot(step=step, turn=turn)
        way_out = self.find_way_out(thing=thing, spot=here, turn=turn, load=load)
        touches_out = self.way_touches
        weight = 9.81 * sum(
            float(self.model.body_subtreemass[self.environment.obj_body_id[name]])
            for name in load
        )
        self.guide(thing=thing, targets=way_out, turn=turn, load_weight=weight)
        still_there = [name for name in self.load_on(thing) if name in load]
        way_in = self.find_way_out(thing=thing, spot=spot, turn=turn_there, load=load)[
            ::-1
        ]
        touches_in = self.way_touches
        self._jump_(thing=thing, load=still_there, goal=way_in[0], turn=turn_there)
        weight = weight if still_there else 0.0
        self.guide(thing=thing, targets=way_in[:2], turn=turn_there, load_weight=weight)
        below = way_in[2] - numpy.array([0, 0, 0.05])
        self.guide(
            thing=thing,
            targets=[way_in[1], below],
            turn=turn_there,
            speed=0.12,
            load_weight=weight,
            until_supported=True,
        )
        self.settle(seconds=0.6)
        return {
            "spot": [float(value) for value in spot],
            "not_free_out": touches_out,
            "not_free_in": touches_in,
            "carried_along": still_there,
        }

    def _expect_together_(self, step: Put) -> None:
        """
        :param step: What is put where; the force between the two is not counted.
        """
        if step.onto in self.names:
            pair = [self.names.index(step.thing), self.names.index(step.onto)]
            self.recorder.put_together[pair, pair[::-1]] = True

    def _jump_(
        self, *, thing: str, load: list[str], goal: numpy.ndarray, turn: Rotation
    ) -> None:
        """
        Skips the trip through the room: the thing and what lies on it are set down in
        the air in front of the target.

        :param thing: The thing.
        :param load: What lies on it.
        :param goal: Where it comes to.
        :param turn: How it is turned there.
        """
        address = self.joint_position[thing]
        old_place = self.data.qpos[address : address + 3].copy()
        old_turn = Rotation.from_quat(
            self.data.qpos[address + 3 : address + 7], scalar_first=True
        )
        change = turn * old_turn.inv()
        for name in (thing, *load):
            place, speed = self.joint_position[name], self.joint_speed[name]
            offset = self.data.qpos[place : place + 3] - old_place
            now = Rotation.from_quat(
                self.data.qpos[place + 3 : place + 7], scalar_first=True
            )
            self.data.qpos[place : place + 3] = goal + change.apply(offset)
            self.data.qpos[place + 3 : place + 7] = (change * now).as_quat(
                scalar_first=True
            )
            self.data.qvel[speed : speed + 6] = 0
        mujoco.mj_forward(self.model, self.data)

    # %% spots

    def find_spot(self, *, step: Put, turn: Rotation) -> tuple[numpy.ndarray, Rotation]:
        """
        :param step: What to put where.
        :param turn: How the thing is turned now.
        :return: Where the thing's origin comes to, and how it is turned there.
        :raises NoRoom: If there is no free spot.
        """
        thing = self.environment.objects[step.thing]
        if isinstance(step, PutBeside):
            turn = self._turn_along_(thing=thing, step=step, turn=turn)
        corners = self._shape_corners_(name=step.thing, turn=turn)
        half = (corners.max(axis=0) - corners.min(axis=0))[:2] / 2
        if isinstance(step, PutBeside):
            point = self._spot_beside_(step=step, half=half)
        elif step.onto in self.environment.objects:
            point = self._spot_in_container_(step=step, half=half)
        else:
            point = self._find_spot_(step=step, corners=corners)
        middle = (corners.min(axis=0) + corners.max(axis=0)) / 2
        origin = [
            point[0] - middle[0],
            point[1] - middle[1],
            point[2] - corners.min(axis=0)[2],
        ]
        return numpy.array(origin), turn

    def _look_down_everywhere_(
        self, *, spot: numpy.ndarray, top: float, half: numpy.ndarray, number: int = 5
    ) -> list[Kitchen.Hit | None]:
        """
        :param spot: The middle of a footprint.
        :param top: From which height to look.
        :param half: Half the size of the footprint.
        :param number: How many points to look at along each side.
        :return: What is below each point of a grid.
        """
        shares = numpy.linspace(-1, 1, number)
        points = [spot + half * numpy.array([x, y]) for x in shares for y in shares]
        look = super()._look_down_
        return [look(spot=point, top=top, half=numpy.zeros(2)) for point in points]

    def _look_down_(
        self, *, spot: numpy.ndarray, top: float, half: numpy.ndarray
    ) -> Kitchen.Hit | None:
        middle = super()._look_down_(spot=spot, top=top, half=half)
        if middle is None or not half.any():
            return middle
        hits = self._look_down_everywhere_(spot=spot, top=top, half=half)
        if None in hits or any(abs(h.height - middle.height) > 0.01 for h in hits):
            return None
        things = {int(self.recorder.thing_of_geom[hit.geom]) for hit in hits}
        return middle if len(things) == 1 else None

    def _shape_corners_(self, *, name: str, turn: Rotation) -> numpy.ndarray:
        """
        :param name: A thing.
        :param turn: How it shall be turned.
        :return: The lowest and the highest corner of the box around its real shape, seen
            from its origin.
        """
        here, now = self.pose(name)
        address = self.joint_position[name]
        kept = self.save()
        self.data.qpos[address + 3 : address + 7] = turn.as_quat(scalar_first=True)
        mujoco.mj_kinematics(self.model, self.data)
        low, high = self.shape_box(name)
        self._restore_(kept)
        return numpy.array([low - here, high - here])

    def _spot_in_container_(self, *, step: Put, half: numpy.ndarray) -> numpy.ndarray:
        """
        :param step: What to put in or on which thing.
        :param half: Half the size of its footprint.
        :return: The lowest place close to the container's middle, the middle itself for a
            thing that is not much smaller.
        """
        low, high = self.shape_box(step.onto)
        middle = ((low + high) / 2)[:2]
        radius = float(self.environment.objects[step.onto].horizontal_radius)
        above = high[2] + 0.4
        room = max(0.0, min(0.6 * radius, radius - float(half.max())))
        best, lowest = None, numpy.inf
        own = self.names.index(step.onto)
        for index in range(150):
            away = room * numpy.sqrt(self.random.uniform()) if index else 0.0
            angle = self.random.uniform(0, 2 * numpy.pi)
            spot = middle + away * numpy.array([numpy.cos(angle), numpy.sin(angle)])
            hits = self._look_down_everywhere_(spot=spot, top=above, half=0.9 * half)
            heights = [hit.height for hit in hits if hit is not None]
            others = numpy.mean(
                [
                    hit is not None
                    and self.recorder.thing_of_geom[hit.geom] not in (own, -1)
                    for hit in hits
                ]
            )
            cost = max(heights, default=numpy.inf) + 0.3 * others + 0.02 * away
            if cost < lowest:
                best, lowest = numpy.array([*spot, max(heights, default=0.0)]), cost
        if best is None:
            raise NoRoom(step=step)
        return best

    def _turn_along_(
        self, *, thing: object, step: PutBeside, turn: Rotation
    ) -> Rotation:
        """
        :param thing: The benchmark's long thing.
        :param step: Where it goes.
        :param turn: How it is turned now.
        :return: The turn at which it lies across the line to the plate.
        """
        across = self._sideways_(step.thing)
        best, narrowest = turn, numpy.inf
        for angle in numpy.arange(0, 180, 5):
            tried = Rotation.from_euler("z", angle, degrees=True) * turn
            corners = tried.apply(numpy.array(thing.get_bbox_points()))
            width = numpy.ptp(corners[:, :2] @ across)
            if width < narrowest - 1e-6:
                best, narrowest = tried, width
        return best

    def _sideways_(self, name: str) -> numpy.ndarray:
        """
        :param name: A thing of the job.
        :return: The direction to the right as seen from the job's stool, as the
            benchmark's check reckons it.
        """
        stool = self.environment.views[SharedName(name).job].stool
        angle = stool.rot - numpy.pi
        return numpy.array([numpy.cos(angle), numpy.sin(angle)])

    def _spot_beside_(self, *, step: PutBeside, half: numpy.ndarray) -> numpy.ndarray:
        """
        :param step: What to put beside what.
        :param half: Half the size of its footprint.
        :return: The free spot closest to the other thing.
        """
        across = self._sideways_(step.thing)
        along = numpy.array([-across[1], across[0]])
        low, high = self.shape_box(step.near)
        middle = self.pose(step.near)[0][:2]
        for away in numpy.arange(0.08, 0.24, 0.01):
            for shift in (0.0, 0.03, -0.03, 0.06, -0.06, 0.09, -0.09):
                spot = middle + step.side * away * across + shift * along
                hit = self._look_down_(spot=spot, top=high[2] + 0.3, half=half)
                if hit is not None and self._supports_(
                    geom=hit.geom, height=hit.height, onto=step.onto
                ):
                    return numpy.array([*spot, hit.height])
        raise NoRoom(step=step)
