"""
Runs the plan of a case and says whether the robot did what the plan is for.

Usage: ``python checks.py <case>``, with the source tree to test on ``PYTHONPATH``.
"""

from __future__ import annotations

import importlib.util
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from bench import Bench


# %% what a run has to show


@dataclass(kw_only=True)
class Check(ABC):
    """
    What must be true in the world after the plan of a case ran.
    """

    @abstractmethod
    def is_met(self, *, bench: Bench) -> bool:
        """
        :return: Whether the robot did what the plan is for.
        """


@dataclass(kw_only=True)
class StandsClearOf(Check):
    """
    The centre of the robot keeps a distance from the outline of a piece of furniture.
    """

    body_name: str
    """
    The furniture.
    """
    minimum_distance: float
    """
    The least distance on the floor, in metres.
    """

    def is_met(self, *, bench: Bench) -> bool:
        body = bench.world.get_body_by_name(name=self.body_name)
        lower, upper = (
            body.combined_mesh.bounds + bench.position(body_name=self.body_name)
        )[:, :2]
        stand = bench.position(body_name=bench.robot.root.name.name)[:2]
        outside = np.maximum(np.maximum(lower - stand, stand - upper), 0.0)
        return float(np.linalg.norm(outside)) >= self.minimum_distance


@dataclass(kw_only=True)
class RestsAtHeight(Check):
    """
    A body ends at a height.
    """

    body_name: str
    """
    The body.
    """
    height: float
    """
    The height of its origin over the floor, in metres.
    """
    tolerance: float = 0.03
    """
    How far off it may be, in metres.
    """

    def is_met(self, *, bench: Bench) -> bool:
        height = bench.position(body_name=self.body_name)[2]
        return bool(abs(height - self.height) <= self.tolerance)


@dataclass(kw_only=True)
class WasLiftedFrom(Check):
    """
    A body ends right above where it stood, held by the robot.
    """

    body_name: str
    """
    The body.
    """
    position: tuple[float, float, float]
    """
    Where it really stood, in metres in the world frame.
    """
    minimum_lift: float = 0.05
    """
    How much higher it has to end, in metres.
    """
    tolerance: float = 0.03
    """
    How far to the side it may end, in metres.
    """

    def is_met(self, *, bench: Bench) -> bool:
        offset = bench.position(body_name=self.body_name) - np.array(self.position)
        return bool(
            np.linalg.norm(offset[:2]) <= self.tolerance
            and offset[2] >= self.minimum_lift
        )


@dataclass(kw_only=True)
class IsClosed(Check):
    """
    A drawer ends closed.
    """

    joint_name: str
    """
    The joint of the drawer.
    """
    tolerance: float = 0.02
    """
    How far it may still stand open, in metres.
    """

    def is_met(self, *, bench: Bench) -> bool:
        joint = bench.world.get_connection_by_name(name=self.joint_name)
        return bool(abs(joint.position) <= self.tolerance)


# %% the check of each case


def checks_by_case() -> dict[str, Check]:
    """
    :return: The check of each case, by the name of the case.
    """
    milk = "milk.stl"
    return {
        "ash": StandsClearOf(body_name="island_countertop", minimum_distance=0.3),
        "birch": RestsAtHeight(body_name=milk, height=0.72 + 0.1),
        "cedar": WasLiftedFrom(body_name=milk, position=(0.9, -1.85, 0.75)),
        "elm": WasLiftedFrom(body_name=milk, position=(1.0, -2.0, 0.6)),
        "fir": IsClosed(joint_name="cabinet10_drawer_middle_joint"),
        "oak": WasLiftedFrom(body_name=milk, position=(1.0, -2.0, 0.6)),
    }


def run_case(*, case: str) -> Bench:
    """
    :return: The bench after the plan of `case` ran.
    """
    plan_file = Path(__file__).parents[1] / "cases" / case / "plan.py"
    specification = importlib.util.spec_from_file_location("plan", plan_file)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module.run()


if __name__ == "__main__":
    [name] = sys.argv[1:]
    met = checks_by_case()[name].is_met(bench=run_case(case=name))
    print(f"check {name}: {'right' if met else 'wrong'}")
