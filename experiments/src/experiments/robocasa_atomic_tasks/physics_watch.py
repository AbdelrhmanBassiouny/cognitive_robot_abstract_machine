"""
Looking at a physical simulation after every one of its steps.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass

import mujoco
from typing_extensions import Iterator

from semantic_digital_twin.adapters.multi_sim import MujocoSim

# %% watching the physics


@dataclass(kw_only=True)
class PhysicsWatch(ABC):
    """
    Takes in the state every step of a physical simulation ends in.
    """

    simulation: MujocoSim
    """
    The physical simulation of the world.
    """

    @contextmanager
    def watching(self) -> Iterator[None]:
        """
        Watch every step of the physics within the context.
        """
        simulator = self.simulation.simulator
        read_data = simulator.read_data_from_simulator

        def read_data_and_watch() -> None:
            read_data()
            self.take_in_step(model=simulator._mj_model, data=simulator._mj_data)

        simulator.read_data_from_simulator = read_data_and_watch
        try:
            yield
        finally:
            simulator.read_data_from_simulator = read_data

    @abstractmethod
    def take_in_step(self, *, model: mujoco.MjModel, data: mujoco.MjData) -> None:
        """
        Take in the state one step of the physics ended in.

        :param model: The model simulated.
        :param data: The state it is in.
        """
