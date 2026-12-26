"""
From where on what happened to a loose thing of a kitchen is damage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np

from experiments.robocasa_atomic_tasks.body_loads import BodyLoad
from experiments.robocasa_atomic_tasks.geometry import BodyBounds
from semantic_digital_twin.world_description.world_entity import Body

# %% damage and its limits


class DamageSign(StrEnum):
    """
    The kinds of damage.
    """

    ON_THE_FLOOR = "on the floor"
    """
    The body lies on the floor and did not before.
    """

    FELL = "fell"
    """
    The body fell freely.
    """

    PRESSED_HARD = "pressed hard"
    """
    One other body pressed on the body.
    """

    TIPPED_OVER = "tipped over"
    """
    The body no longer stands upright.
    """


@dataclass(kw_only=True, frozen=True)
class DamageLimits:
    """
    From where on what a body went through counts as damage.
    """

    floor_height: float = 0.10
    """
    A body whose lowest point is lower than this is on the floor, in metres.
    """

    fall: float = 0.20
    """
    How deep a body falls freely, in metres.
    """

    force: float = 100.0
    """
    How hard one other body presses on a body, in newtons.
    """

    tilt: float = 45.0
    """
    How far a body that is to stand upright leans, in degrees.
    """


@dataclass(kw_only=True, frozen=True)
class Damage:
    """
    One kind of damage to one body.
    """

    body_name: str
    """
    The name of the body.
    """

    sign: DamageSign
    """
    What happened to it.
    """

    amount: float
    """
    How much, in the unit of the limit it went over.
    """


# %% finding damage


@dataclass(kw_only=True)
class DamageCheck:
    """
    Finds the damage to bodies since the state of the world it was created in.
    """

    bodies: list[Body]
    """
    The bodies checked.
    """

    upright_bodies: list[Body] = field(default_factory=list)
    """
    The bodies among :attr:`bodies` that are to stay upright, such as a plate.
    """

    limits: DamageLimits = field(default_factory=DamageLimits)
    """
    From where on something is damage.
    """

    lowest_points_at_the_start: dict[str, float] = field(init=False)
    """
    How high the lowest point of each body was at the start, in metres, by its name.
    """

    upward_directions_at_the_start: dict[str, np.ndarray] = field(init=False)
    """
    The direction in each upright body that pointed up at the start, by its name.
    """

    def __post_init__(self) -> None:
        self.lowest_points_at_the_start = {
            body.name.name: self._lowest_point(body=body) for body in self.bodies
        }
        self.upward_directions_at_the_start = {
            body.name.name: body.global_pose.to_np()[2, :3]
            for body in self.upright_bodies
        }

    def find_damages(self, *, loads: dict[str, BodyLoad]) -> list[Damage]:
        """
        :param loads: What each body went through since the start, by its name.
        :return: The damage to the bodies since the start.
        """
        limits = self.limits
        found = []
        for body in self.bodies:
            name = body.name.name
            load = loads[name]
            lowest = self._lowest_point(body=body)
            tilt = self._tilt(body=body) if body in self.upright_bodies else 0.0
            fell_to_the_floor = (
                lowest < limits.floor_height <= self.lowest_points_at_the_start[name]
            )
            found += [
                Damage(body_name=name, sign=sign, amount=amount)
                for sign, amount, is_damage in (
                    (DamageSign.ON_THE_FLOOR, lowest, fell_to_the_floor),
                    (
                        DamageSign.FELL,
                        load.deepest_fall,
                        load.deepest_fall >= limits.fall,
                    ),
                    (
                        DamageSign.PRESSED_HARD,
                        load.strongest_press,
                        load.strongest_press >= limits.force,
                    ),
                    (DamageSign.TIPPED_OVER, tilt, tilt >= limits.tilt),
                )
                if is_damage
            ]
        return found

    @staticmethod
    def _lowest_point(*, body: Body) -> float:
        """
        :return: How high the lowest point of `body` is, in metres.
        """
        return float(BodyBounds(body._world).of_branch(body).lower[2])

    def _tilt(self, *, body: Body) -> float:
        """
        :return: How far `body` leans from how it stood at the start, in degrees; turning
            on the spot is no tilt.
        """
        upward = (
            body.global_pose.to_np()[:3, :3]
            @ self.upward_directions_at_the_start[body.name.name]
        )
        return float(np.degrees(np.arccos(np.clip(upward[2], -1.0, 1.0))))
