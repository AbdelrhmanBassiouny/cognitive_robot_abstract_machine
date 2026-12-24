"""
A simulated kitchen of the benchmark: puts things in place, lets physics settle and asks the
benchmark's own check. Runs in the simulator's Python environment, see the README.
"""

from __future__ import annotations

import inspect
import sys
from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from itertools import product

import mujoco
import numpy
import robocasa  # noqa: F401  (registers the kitchens)
import robosuite
from robocasa.models.fixtures import Counter as Worktop
from robocasa.models.fixtures import Fixture, Fridge
from robocasa.utils import object_utils
from robosuite.controllers import load_composite_controller_config
from scipy.spatial.transform import Rotation

from hidden_changes import HiddenChange
from recipes import Put, SetOpening, Step, Support
from situation import Place, Situation, TaskStates, Thing

# %% exceptions


@dataclass(kw_only=True)
class NoRoom(Exception):
    """
    Raised when no free spot was found for a thing.
    """

    step: Put
    """
    The step that could not be done.
    """

    def __str__(self) -> str:
        """
        :return: What could not be placed.
        """
        return f"no free spot for {self.step.thing} on {self.step.onto}"


@dataclass(kw_only=True)
class OtherKitchen(Exception):
    """
    Raised when the benchmark does not draw the recorded kitchen again.
    """

    task: str
    """
    The benchmark's class.
    """

    def __str__(self) -> str:
        """
        :return: Which kitchen was not found again.
        """
        return f"the recorded kitchen of {self.task} was not drawn again"


# %% the kitchen


@dataclass(kw_only=True)
class Kitchen:
    """
    One task in one kitchen.
    """

    task: str
    """
    The benchmark's class.
    """

    seed: int
    """
    Draws the kitchen, its objects and the free spots.
    """

    environment: object = field(init=False)
    """
    The benchmark's environment.
    """

    random: numpy.random.Generator = field(init=False)
    """
    Draws the free spots.
    """

    start_positions: numpy.ndarray = field(init=False)
    """
    The simulator's joint positions before anything was done.
    """

    start_poses: dict[str, tuple[numpy.ndarray, Rotation]] = field(init=False)
    """
    Where each thing was at the start.
    """

    def __post_init__(self) -> None:
        """
        Opens the kitchen and lets it come to rest.
        """
        self.environment = robosuite.make(
            env_name=self.task,
            robots="PandaOmron",
            controller_configs=load_composite_controller_config(
                controller=None, robot="PandaOmron"
            ),
            has_renderer=False,
            has_offscreen_renderer=False,
            use_camera_obs=False,
            use_object_obs=True,
            ignore_done=True,
            seed=self.seed,
            layout_and_style_ids=[(number, number) for number in range(1, 11)],
            translucent_robot=False,
            obj_registries=("objaverse", "lightwheel", "aigen"),
        )
        self.environment.reset()
        self.random = numpy.random.default_rng(self.seed)
        self.settle(seconds=1.0)
        self.start_positions = self.environment.sim.data.qpos.copy()
        self.start_poses = {name: self.pose(name) for name in self.environment.objects}

    # %% simulator

    def settle(self, *, seconds: float) -> None:
        """
        Lets time pass while the robot stands still.

        :param seconds: How long.
        """
        still = numpy.zeros(self.environment.action_dim)
        for _ in range(round(seconds * self.environment.control_freq)):
            self.environment.step(still)

    def restart(self) -> None:
        """
        Puts everything back to where it was at the start.
        """
        simulation = self.environment.sim
        simulation.data.qpos[:] = self.start_positions
        simulation.data.qvel[:] = 0
        simulation.forward()
        self.environment.update_state()

    def pose(self, name: str) -> tuple[numpy.ndarray, Rotation]:
        """
        :param name: The benchmark's name of a thing.
        :return: Where it is and how it is turned.
        """
        body = self.environment.obj_body_id[self.environment.objects[name].name]
        data = self.environment.sim.data
        turn = Rotation.from_quat(data.body_xquat[body], scalar_first=True)
        return data.body_xpos[body].copy(), turn

    def corners(self, name: str) -> numpy.ndarray:
        """
        :param name: The benchmark's name of a thing.
        :return: The corners of its bounding box.
        """
        position, turn = self.pose(name)
        points = self.environment.objects[name].get_bbox_points(
            trans=position, rot=turn.as_quat()
        )
        return numpy.array(points)

    def shape_box(self, name: str) -> tuple[numpy.ndarray, numpy.ndarray]:
        """
        :param name: The benchmark's name of a thing.
        :return: The lowest and the highest corner of the box around its real shape, which is
            tighter than the benchmark's own bounding box.
        """
        model = self.environment.sim.model._model
        data = self.environment.sim.data._data
        points = []
        for geom_name in self.environment.objects[name].contact_geoms:
            geom = self.environment.sim.model.geom_name2id(geom_name)
            if model.geom_type[geom] == mujoco.mjtGeom.mjGEOM_MESH:
                mesh = model.geom_dataid[geom]
                first = model.mesh_vertadr[mesh]
                local = model.mesh_vert[first : first + model.mesh_vertnum[mesh]]
            else:
                middle, half = model.geom_aabb[geom, :3], model.geom_aabb[geom, 3:]
                signs = numpy.array(list(product((-1, 1), repeat=3)))
                local = middle + signs * half
            turn = data.geom_xmat[geom].reshape(3, 3)
            points.append(local @ turn.T + data.geom_xpos[geom])
        everything = numpy.concatenate(points)
        return everything.min(axis=0), everything.max(axis=0)

    @cached_property
    def references(self) -> dict[str, Fixture]:
        """
        :return: The furniture by every name the task has for it.
        """
        values = {
            name: value[0] if isinstance(value, tuple) else value
            for name, value in self.environment.fixture_refs.items()
        }
        return {
            name: value for name, value in values.items() if isinstance(value, Fixture)
        }

    @cached_property
    def furniture(self) -> dict[str, Fixture]:
        """
        :return: The furniture and machines the task refers to, each once, by the first name it has.
        """
        found: dict[str, Fixture] = {}
        for name, fixture in self.references.items():
            if "stool" not in name and all(
                fixture is not known for known in found.values()
            ):
                found[name] = fixture
        return found

    # %% doing steps

    def do(self, step: Step) -> None:
        """
        Does one step and lets things settle a little.

        :param step: The step.
        """
        if isinstance(step, SetOpening):
            self._set_opening_(step)
        else:
            self._put_(step)
        self.settle(seconds=0.4)

    def _set_opening_(self, step: SetOpening) -> None:
        """
        :param step: Which door or drawer to open, and how far.
        """
        furniture = self.references[step.furniture]
        joints = [
            joint
            for joint in furniture._joint_infos
            if all(
                word in joint.lower().replace(furniture.name.lower(), "")
                for word in step.joints
            )
        ]
        furniture.set_joint_state(
            env=self.environment, min=step.opening, max=step.opening, joint_names=joints
        )
        self.environment.sim.forward()
        self.environment.update_state()

    def _put_(self, step: Put) -> None:
        """
        :param step: What to put where.
        """
        thing = self.environment.objects[step.thing]
        turn = self.start_poses[step.thing][1]
        if step.upside_down:
            turn = Rotation.from_euler("x", 180, degrees=True) * turn
        corners = turn.apply(numpy.array(thing.get_bbox_points()))
        spot = self._find_spot_(step=step, corners=corners)
        middle = (corners.min(axis=0) + corners.max(axis=0)) / 2
        lowest = corners.min(axis=0)[2]
        position = numpy.array(
            [spot[0] - middle[0], spot[1] - middle[1], spot[2] - lowest + 0.004]
        )
        data = self.environment.sim.data
        data.set_joint_qpos(
            thing.joints[0],
            numpy.concatenate([position, turn.as_quat(scalar_first=True)]),
        )
        data.set_joint_qvel(thing.joints[0], numpy.zeros(6))
        self.environment.sim.forward()
        self._lift_clear_(thing=thing)

    def _lift_clear_(self, *, thing: object, most: int = 40) -> None:
        """
        Lifts a thing until it touches nothing, so that it falls the last bit instead of
        starting inside something.

        :param thing: The benchmark's thing.
        :param most: How many times to lift it by 5 mm at most.
        """
        simulation = self.environment.sim
        address = simulation.model.get_joint_qpos_addr(thing.joints[0])[0]
        for _ in range(most):
            if not self.environment.check_contact(thing):
                return
            simulation.data.qpos[address + 2] += 0.005
            simulation.forward()

    def _find_spot_(self, *, step: Put, corners: numpy.ndarray) -> numpy.ndarray:
        """
        :param step: What to put where.
        :param corners: The corners of the thing's box, turned as it will stand.
        :return: The point its lowest side's middle comes to.
        :raises NoRoom: If no free spot was found.
        """
        half = (corners.max(axis=0) - corners.min(axis=0))[:2] / 2
        if step.onto in self.environment.objects:
            return self._spot_on_thing_(step=step, half=half)
        if step.region is not None:
            return self._spot_inside_(
                step=step, half=half, height=numpy.ptp(corners[:, 2])
            )
        return self._spot_on_top_(step=step, half=half)

    def _spot_on_thing_(self, *, step: Put, half: numpy.ndarray) -> numpy.ndarray:
        """
        :param step: What to put on which thing.
        :param half: Half the size of its footprint.
        :return: A spot over the thing's middle, or beside it.
        """
        below = self.corners(step.onto)
        middle = (below.min(axis=0) + below.max(axis=0)) / 2
        if step.aside:
            radius = self.environment.objects[step.onto].horizontal_radius
            away = radius * step.aside
            for _ in range(200):
                angle = self.random.uniform(0, 2 * numpy.pi)
                spot = middle[:2] + away * numpy.array(
                    [numpy.cos(angle), numpy.sin(angle)]
                )
                hit = self._look_down_(
                    spot=spot, top=below.max(axis=0)[2] + 0.3, half=half
                )
                if hit is not None and self._thing_of_geom_(hit.geom) is None:
                    return numpy.array([*spot, hit.height])
            raise NoRoom(step=step)
        shorter = (
            numpy.array([0.0, 1.0]) if half[0] > half[1] else numpy.array([1.0, 0.0])
        )
        spot = middle[:2] + step.shift * shorter
        inner = self._look_down_(
            spot=spot, top=below.max(axis=0)[2] + 0.3, half=numpy.zeros(2)
        )
        if step.shift:
            return numpy.array([*spot, inner.height])
        lying = [
            self.corners(name)
            for name in self.environment.objects
            if name not in (step.onto, step.thing)
            and self.environment.check_contact(
                self.environment.objects[name], self.environment.objects[step.onto]
            )
            and numpy.linalg.norm(self.pose(name)[0][:2] - middle[:2])
            < self.environment.objects[step.onto].horizontal_radius
        ]
        if not lying:
            return numpy.array([*middle[:2], inner.height])
        side = 0.035 if len(lying) % 2 else -0.035
        top = max(corners.max(axis=0)[2] for corners in lying)
        beside = middle[:2] + numpy.array([side, 0.0])
        return numpy.array([*beside, top])

    def _spot_inside_(
        self, *, step: Put, half: numpy.ndarray, height: float
    ) -> numpy.ndarray:
        """
        :param step: What to put into which part of which furniture.
        :param half: Half the size of its footprint.
        :param height: How high it is.
        :return: A free spot at the bottom of that part.
        """
        furniture = self.references[step.onto]
        regions = self._regions_(furniture=furniture, wanted=step.region)
        for _ in range(400):
            name = regions[self.random.integers(len(regions))]
            corner, along, across, up = furniture.get_int_sites(relative=False)[name]
            if up[2] - corner[2] < height:
                continue
            share = self.random.uniform(0.05, 0.95, size=2)
            spot = corner + share[0] * (along - corner) + share[1] * (across - corner)
            low = numpy.minimum(corner, numpy.minimum(along, across))[:2] + half
            high = numpy.maximum(corner, numpy.maximum(along, across))[:2] - half
            if (low > high).any():
                low = high = (low + high) / 2
            spot[:2] = numpy.clip(spot[:2], low, high)
            if self._is_free_(spot=spot, half=half, height=height, but=step.thing):
                return spot
        raise NoRoom(step=step)

    def _regions_(self, *, furniture: Fixture, wanted: str) -> list[str]:
        """
        :param furniture: The furniture.
        :param wanted: Which of its parts.
        :return: The names of these parts.
        """
        if wanted == "target rack":
            index = -1 if self.environment.move_direction == "up" else -2
            return list(
                furniture.get_reset_regions(
                    self.environment, compartment="freezer", rack_index=index
                )
            )
        names = list(furniture.get_int_sites())
        return [name for name in names if wanted == "any" or wanted in name]

    def _spot_on_top_(self, *, step: Put, half: numpy.ndarray) -> numpy.ndarray:
        """
        :param step: What to put on which furniture.
        :param half: Half the size of its footprint.
        :return: A free spot on it, at the wanted distance.
        """
        own = numpy.array(self.start_poses[step.thing][0])
        middle, reach, top = own[:2], 2.5, 1.35
        if step.near is not None:
            low, high = self._box_(step.near)
            middle = ((low + high) / 2)[:2]
            reach = min(step.distance[1] + numpy.linalg.norm(high - low), 5.0)
        if step.onto == Support.FLOOR:
            top = 0.7
        elif step.onto != Support.ANY_COUNTER:
            low, high = self._box_(step.onto)
            middle, reach = (
                ((low + high) / 2)[:2],
                numpy.linalg.norm((high - low)[:2]) / 2,
            )
            top = high[2] + 0.3
        for _ in range(4000):
            spot = middle + self.random.uniform(-reach, reach, size=2)
            if step.near is not None:
                low, high = self._box_(step.near)
                outside = numpy.maximum(
                    0, numpy.maximum(low[:2] - spot - half, spot - half - high[:2])
                )
                if (
                    not step.distance[0]
                    <= numpy.linalg.norm(outside)
                    <= step.distance[1]
                ):
                    continue
            hit = self._look_down_(spot=spot, top=top, half=half)
            if hit is not None and self._supports_(
                geom=hit.geom, height=hit.height, onto=step.onto
            ):
                return numpy.array([*spot, hit.height])
        raise NoRoom(step=step)

    # %% looking

    @dataclass(kw_only=True)
    class Hit:
        """
        What lies below a spot.
        """

        geom: int
        """
        The shape found.
        """

        height: float
        """
        How high it is.
        """

    def _look_down_(
        self, *, spot: numpy.ndarray, top: float, half: numpy.ndarray
    ) -> Kitchen.Hit | None:
        """
        :param spot: Where to look.
        :param top: From which height.
        :param half: Half the size of the footprint that has to be free and level.
        :return: What is below, None where it is not level or nothing.
        """
        simulation = self.environment.sim
        hits = []
        for corner in ((0, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            x, y = spot + half * numpy.array(corner)
            geom = numpy.array([-1], dtype=numpy.int32)
            collides = numpy.array([1, 0, 0, 0, 0, 0], dtype=numpy.uint8)
            depth = mujoco.mj_ray(
                simulation.model._model,
                simulation.data._data,
                numpy.array([x, y, top]),
                numpy.array([0.0, 0.0, -1.0]),
                collides,
                1,
                -1,
                geom,
            )
            if depth < 0:
                return None
            hits.append(self.Hit(geom=int(geom[0]), height=top - depth))
        heights = [hit.height for hit in hits]
        return hits[0] if max(heights) - min(heights) < 0.01 else None

    def _thing_of_geom_(self, geom: int) -> str | None:
        """
        :param geom: A shape of the simulator.
        :return: The benchmark's name of the thing it belongs to, None for anything fixed.
        """
        name = self.environment.sim.model.geom_id2name(geom) or ""
        for key, thing in self.environment.objects.items():
            if name in thing.contact_geoms:
                return key
        return None

    def _supports_(self, *, geom: int, height: float, onto: str) -> bool:
        """
        :param geom: The shape found below a spot.
        :param height: How high it is.
        :param onto: What is wanted there.
        :return: Whether it is that.
        """
        name = self.environment.sim.model.geom_id2name(geom) or ""
        if onto == Support.FLOOR:
            return height < 0.02
        if onto == Support.ANY_COUNTER:
            return any(
                name in fixture.contact_geoms
                for fixture in self.environment.fixtures.values()
                if isinstance(fixture, Worktop)
            )
        return name in self.references[onto].contact_geoms

    def _is_free_(
        self, *, spot: numpy.ndarray, half: numpy.ndarray, height: float, but: str
    ) -> bool:
        """
        :param spot: The middle of the lowest side of a box.
        :param half: Half the size of its footprint.
        :param height: Its height.
        :param but: The thing that may be there.
        :return: Whether no other thing's box is in it.
        """
        low = numpy.array([*(spot[:2] - half), spot[2]])
        high = numpy.array([*(spot[:2] + half), spot[2] + height])
        for name in self.environment.objects:
            other_low, other_high = self._box_(name)
            if name != but and (low < other_high).all() and (other_low < high).all():
                return False
        return True

    def _box_(self, name: str) -> tuple[numpy.ndarray, numpy.ndarray]:
        """
        :param name: The benchmark's name of a thing or a piece of furniture.
        :return: The lowest and the highest corner of the box around it.
        """
        if name in self.environment.objects:
            corners = self.corners(name)
        else:
            corners = numpy.array(
                self.references[name].get_ext_sites(all_points=True, relative=False)
            )
        return corners.min(axis=0), corners.max(axis=0)

    # %% telling

    @cached_property
    def words(self) -> dict[str, str]:
        """
        :return: The everyday name of every thing, by the benchmark's name.
        """
        plain = {
            name: self.environment.get_obj_lang(name)
            for name in self.environment.objects
        }
        many = Counter(plain.values())
        seen: Counter[str] = Counter()
        words = {}
        for name, word in plain.items():
            seen[word] += 1
            words[name] = f"{word} {seen[word]}" if many[word] > 1 else word
        return words

    @cached_property
    def furniture_words(self) -> dict[str, str]:
        """
        :return: The name of every fixture of the kitchen, by the simulator's name.
        """
        words = {
            fixture.name: name.replace("_", " ")
            for name, fixture in self.furniture.items()
        }
        number = 0
        for fixture in self.environment.fixtures.values():
            if fixture.name in words:
                continue
            number += 1
            kind = (
                "counter"
                if isinstance(fixture, Worktop)
                else type(fixture).__name__.lower()
            )
            words[fixture.name] = f"another {kind} ({number})"
        return words

    def situation(self) -> Situation:
        """
        :return: What is known about the kitchen now.
        """
        return Situation(
            things=[self._describe_thing_(name) for name in self.environment.objects],
            places=[self._describe_place_(name) for name in self.furniture],
        )

    def _describe_place_(self, name: str) -> Place:
        """
        :param name: The task's name of a piece of furniture.
        :return: What is known about it.
        """
        furniture = self.furniture[name]
        joints = [
            joint
            for joint in furniture._joint_infos
            if ("door" in joint.lower() or "drawer" in joint.lower())
        ]
        state = furniture.get_joint_state(self.environment, joints) if joints else {}
        return Place(
            name=self.furniture_words[furniture.name],
            openings={
                joint.replace(furniture.name, "").strip("_").replace("_", " "): round(
                    float(opening), 3
                )
                for joint, opening in state.items()
            },
        )

    def _describe_thing_(self, name: str) -> Thing:
        """
        :param name: The benchmark's name of a thing.
        :return: What is known about it.
        """
        environment = self.environment
        position, turn = self.pose(name)
        start_position, start_turn = self.start_poses[name]
        up = (turn * start_turn.inv()).apply([0, 0, 1])[2]
        low, high = self.shape_box(name)
        others = [other for other in environment.objects if other != name]
        gaps = {
            self.words[other]: self._gap_(low, high, *self.shape_box(other))
            for other in others
        }
        gaps |= {
            self.furniture_words[fixture.name]: self._gap_(
                low, high, *self._box_(place)
            )
            for place, fixture in self.furniture.items()
        }
        return Thing(
            name=self.words[name],
            x=round(float(position[0]), 3),
            y=round(float(position[1]), 3),
            height_above_floor=round(float(low[2]), 3),
            radius=round(float(environment.objects[name].horizontal_radius), 3),
            tilt=round(float(numpy.degrees(numpy.arccos(numpy.clip(up, -1, 1)))), 0),
            touching=self._touching_(name),
            inside=self._inside_(name),
            gap_to=gaps,
            centre_distance_to={
                self.words[other]: round(
                    float(numpy.linalg.norm(position[:2] - self.pose(other)[0][:2])), 3
                )
                for other in others
            },
            moved=round(float(numpy.linalg.norm(position - start_position)), 3),
        )

    @staticmethod
    def _gap_(
        low: numpy.ndarray,
        high: numpy.ndarray,
        other_low: numpy.ndarray,
        other_high: numpy.ndarray,
    ) -> float:
        """
        :param low: The lowest corner of a box.
        :param high: Its highest corner.
        :param other_low: The lowest corner of another box.
        :param other_high: Its highest corner.
        :return: The free distance between them, 0 where they overlap.
        """
        apart = numpy.maximum(0, numpy.maximum(other_low - high, low - other_high))
        return round(float(numpy.linalg.norm(apart)), 3)

    def _touching_(self, name: str) -> list[str]:
        """
        :param name: The benchmark's name of a thing.
        :return: The names of everything it touches.
        """
        environment = self.environment
        thing = environment.objects[name]
        found = [
            self.words[other]
            for other in environment.objects
            if other != name
            and environment.check_contact(thing, environment.objects[other])
        ]
        found += [
            self.furniture_words[fixture.name]
            for fixture in environment.fixtures.values()
            if environment.check_contact(thing, fixture)
        ]
        if self.shape_box(name)[0][2] < 0.02:
            found.append("floor")
        return sorted(set(found))

    def _inside_(self, name: str) -> list[str]:
        """
        :param name: The benchmark's name of a thing.
        :return: The names of the enclosed places all of it is in, with the benchmark's tolerance.
        """
        found = []
        for furniture in self.furniture.values():
            if isinstance(furniture, Worktop):
                continue
            word = self.furniture_words[furniture.name]
            labels = self._region_words_(furniture)
            every_site = furniture.get_int_sites
            for region, label in labels.items():
                furniture.get_int_sites = lambda relative=False, only=region: {
                    only: every_site(relative=relative)[only]
                }
                if object_utils.obj_inside_of(self.environment, name, furniture.name):
                    found.append(f"{word}, {label}")
            furniture.get_int_sites = every_site
        return found

    def _region_words_(self, furniture: Fixture) -> dict[str, str]:
        """
        :param furniture: A piece of furniture.
        :return: Words for each part of its inside, by the simulator's name of it.
        """
        if not isinstance(furniture, Fridge):
            return {name: name.replace("_", " ") for name in furniture.get_int_sites()}
        words = {}
        for compartment in ("fridge", "freezer"):
            for sort in ("shelf", "drawer"):
                regions = list(
                    furniture.get_reset_regions(
                        self.environment,
                        compartment=compartment,
                        z_range=(-10, 10),
                        reg_type=sort,
                    )
                )
                for rank, region in enumerate(reversed(regions), start=1):
                    words[region] = f"{compartment} {sort} {rank} from the top"
        return words

    # %% judging

    def check_source(self) -> str:
        """
        :return: The code of the benchmark's own check, with the methods of its class it calls.
        """
        task = type(self.environment)
        methods = [
            method
            for name, method in vars(task).items()
            if inspect.isfunction(method)
            and name not in ("__init__", "_get_obj_cfgs", "_setup_scene", "get_ep_meta")
            and name != "_setup_kitchen_references"
        ]
        return "\n".join(inspect.getsource(method) for method in methods)

    def changed_class(self, *, change: HiddenChange) -> type:
        """
        :param change: A changed check.
        :return: The task's class with the changed check in place of its own.
        """
        original = type(self.environment)
        space = dict(vars(sys.modules[original.__module__]))
        before = set(space)
        exec(compile(change.source, "changed check", "exec"), space)
        methods = {name: value for name, value in space.items() if name not in before}
        return type("Changed", (original,), methods)

    def is_accepted(self) -> bool:
        """
        :return: Whether the benchmark's own check calls the task done now.
        """
        return bool(self.environment._check_success())


# %% opening a recorded kitchen


def reopen(*, states: TaskStates, tries: int = 10) -> Kitchen:
    """
    :param states: A task with its end states.
    :param tries: How often to open it; the benchmark now and then draws other objects
        from the same seed.
    :return: The same kitchen.
    :raises OtherKitchen: If it was not drawn again.
    """
    for _ in range(tries):
        kitchen = Kitchen(task=states.task, seed=states.seed)
        if kitchen.situation().is_close_to(states.start):
            return kitchen
        kitchen.environment.close()
    raise OtherKitchen(task=states.task)
