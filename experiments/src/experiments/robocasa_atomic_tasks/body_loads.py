"""
What the loose things of a kitchen go through while a robot works in it: how deep they
fall and how hard they are pressed, watched at every step of the physical simulation.
"""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field

import mujoco
import numpy as np
from typing_extensions import Iterator

from semantic_digital_twin.adapters.multi_sim import MujocoSim
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import Connection6DoF
from semantic_digital_twin.world_description.world_entity import Body

# %% the worst a body went through


@dataclass(kw_only=True)
class BodyLoad:
    """
    The worst a body went through while it was watched.
    """

    deepest_fall: float = 0.0
    """
    The deepest free fall, in metres.
    """

    strongest_press: float = 0.0
    """
    The hardest one other body pressed on it, in newtons.
    """

    pressed_by: str | None = None
    """
    The name of the body that pressed hardest, as the physical simulation names it.
    """


# %% watching bodies


@dataclass(kw_only=True)
class BodyLoadWatch:
    """
    Watches bodies that no joint holds in a physical simulation.
    """

    simulation: MujocoSim
    """
    The physical simulation of the world.
    """

    bodies: list[Body]
    """
    The bodies watched, each with the bodies fixed to it.
    """

    averaged_steps: int = 5
    """
    Over how many steps of the physics a force is averaged.
    """

    loads: dict[str, BodyLoad] = field(init=False)
    """
    What each body went through, by its name.
    """

    _watched_index_of_geom: np.ndarray | None = field(init=False, default=None)
    """
    The index in :attr:`bodies` of the body each geom belongs to, -1 for any other geom.
    """

    _model_body_ids: list[int] = field(init=False, default_factory=list)
    """
    The physical simulation's identifiers of :attr:`bodies`.
    """

    _indexed_model: mujoco.MjModel | None = field(init=False, default=None)
    """
    The model :attr:`_watched_index_of_geom` was made for.
    """

    _heights_without_support: dict[int, float] = field(init=False, default_factory=dict)
    """
    How high each body in the air was when it left what carried it, by its index.
    """

    _recent_forces: deque[dict[tuple[int, int], float]] = field(init=False)
    """
    The forces of the last steps, by the index of a watched body and the physical
    simulation's identifier of the body pressing on it.
    """

    def __post_init__(self) -> None:
        self.loads = {body.name.name: BodyLoad() for body in self.bodies}
        self._recent_forces = deque(maxlen=self.averaged_steps)

    @staticmethod
    def find_loose_bodies(*, world: World, robot: AbstractRobot) -> list[Body]:
        """
        :param world: A world.
        :param robot: The robot acting in it.
        :return: The bodies that no joint holds, without the robot's.
        """
        robot_bodies = set(robot.bodies)
        return [
            connection.child
            for connection in world.connections
            if isinstance(connection, Connection6DoF)
            and connection.child not in robot_bodies
        ]

    @contextmanager
    def watching(self) -> Iterator[None]:
        """
        Watch the bodies at every step of the physics within the context.
        """
        simulator = self.simulation.simulator
        read_data = simulator.read_data_from_simulator

        def read_data_and_watch() -> None:
            read_data()
            self._watch_step()

        simulator.read_data_from_simulator = read_data_and_watch
        try:
            yield
        finally:
            simulator.read_data_from_simulator = read_data

    def _watch_step(self) -> None:
        """
        Take in the state one step of the physics ended in.
        """
        model = self.simulation.simulator._mj_model
        data = self.simulation.simulator._mj_data
        if model is not self._indexed_model:
            self._index_the_geoms(model=model)
        forces: dict[tuple[int, int], float] = {}
        supported = set()
        touching_pairs = []
        force = np.zeros(6)
        watched = self._watched_index_of_geom[data.contact.geom].reshape(-1, 2)
        for contact in np.flatnonzero((watched >= 0).any(axis=1)):
            pair = watched[contact]
            if data.contact.efc_address[contact] < 0 or pair[0] == pair[1]:
                continue
            mujoco.mj_contactForce(model, data, contact, force)
            for side in (0, 1):
                if pair[side] < 0:
                    continue
                other_geom = data.contact.geom[contact][1 - side]
                key = (int(pair[side]), int(model.geom_bodyid[other_geom]))
                forces[key] = forces.get(key, 0.0) + abs(float(force[0]))
            if (pair < 0).any():
                supported.add(int(pair.max()))
            else:
                touching_pairs.append(set(pair.tolist()))
        self._take_in_the_forces(model=model, forces=forces)
        self._take_in_the_falls(
            data=data,
            supported=self._supported_through_others(
                supported=supported, touching_pairs=touching_pairs
            ),
        )

    def _index_the_geoms(self, *, model: mujoco.MjModel) -> None:
        """
        Note which body each geom of `model` belongs to.
        """
        names = self.simulation.synchronizer.element_names
        index_of_body = {
            model.body(names.element_name(entity=body)).id: index
            for index, body in enumerate(self.bodies)
        }
        # a parent is numbered before its children
        watched_index = np.full(model.nbody, -1)
        for body in range(1, model.nbody):
            watched_index[body] = index_of_body.get(
                body, watched_index[model.body_parentid[body]]
            )
        self._watched_index_of_geom = watched_index[model.geom_bodyid]
        self._model_body_ids = list(index_of_body)
        self._indexed_model = model

    @staticmethod
    def _supported_through_others(
        *, supported: set[int], touching_pairs: list[set[int]]
    ) -> set[int]:
        """
        :param supported: The watched bodies that touch something not watched.
        :param touching_pairs: The watched bodies that touch each other.
        :return: `supported` with the bodies that touch one of them, directly or through
            others.
        """
        supported = set(supported)
        waiting = list(touching_pairs)
        while reached := [pair for pair in waiting if pair & supported]:
            supported = supported.union(*reached)
            waiting = [pair for pair in waiting if not pair & supported]
        return supported

    def _take_in_the_forces(
        self, *, model: mujoco.MjModel, forces: dict[tuple[int, int], float]
    ) -> None:
        """
        Note where a force, averaged over the last steps, is the strongest yet.
        """
        self._recent_forces.append(forces)
        for index, other in forces:
            average = (
                sum(step.get((index, other), 0.0) for step in self._recent_forces)
                / self.averaged_steps
            )
            load = self.loads[self.bodies[index].name.name]
            if average > load.strongest_press:
                load.strongest_press = average
                load.pressed_by = model.body(other).name

    def _take_in_the_falls(self, *, data: mujoco.MjData, supported: set[int]) -> None:
        """
        Note how deep the bodies without support have fallen since they lost it.
        """
        for index, model_body in enumerate(self._model_body_ids):
            height = float(data.xipos[model_body][2])
            left_at = self._heights_without_support.get(index)
            if left_at is not None:
                load = self.loads[self.bodies[index].name.name]
                load.deepest_fall = max(load.deepest_fall, left_at - height)
            if index in supported:
                self._heights_without_support.pop(index, None)
            elif left_at is None:
                self._heights_without_support[index] = height
