"""
Draws the stations of a fleet: which one is built like which, and what their objects
bear.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import cached_property

from failures import Colour, ObjectKind
from statements import Strength

# %% one station


@dataclass(kw_only=True, frozen=True)
class DrawnStation:
    """
    A station as it really is.
    """

    number: int
    """
    Its number.
    """

    model: int | None
    """
    The station it is built like, ``None`` when there is none.
    """

    strengths: tuple[Strength, ...]
    """
    What the objects of every kind and colour bear there.
    """

    def bears(self, *, kind: ObjectKind, colour: Colour) -> bool:
        """
        :param kind: What stands before the robot.
        :param colour: Its colour.
        :return: Whether it bears the harder squeeze or pull there.
        """
        [found] = [
            one.bears
            for one in self.strengths
            if (one.kind, one.colour) == (kind, colour)
        ]
        return found


# %% all of them


@dataclass(kw_only=True)
class Fleet:
    """
    All stations of a lot, in families of five that are built like each other.

    In each family the second and the fourth station are built like the first, the third
    like the second, and the fifth like the fourth.
    """

    lot_number: int
    """
    Which lot it is.
    """

    number_of_stations: int = 100
    """
    How many stations there are.
    """

    number_of_small_stations: int = 20
    """
    How many of them the smaller knowledge is about.
    """

    number_of_simulated_stations: int = 12
    """
    How many of these stand in the simulation.
    """

    share_of_exceptions: float = 0.08
    """
    How often an object bears something else than at the station that is the model.
    """

    @cached_property
    def draws(self) -> random.Random:
        """
        Where the lots for the stations come from.
        """
        return random.Random(f"chained knowledge, stations of lot {self.lot_number}")

    @cached_property
    def stations(self) -> dict[int, DrawnStation]:
        """
        Every station by its number, in the order in which they were drawn.
        """
        numbers = list(range(1, self.number_of_stations + 1))
        self.draws.shuffle(numbers)
        found: dict[int, DrawnStation] = {}
        for place, number in enumerate(numbers):
            model = numbers[place - self.steps_back[place % len(self.steps_back)]]
            if model == number:
                strengths = [
                    Strength(kind=kind, colour=colour, bears=self.draws.random() < 0.5)
                    for kind in ObjectKind
                    for colour in Colour
                ]
            else:
                strengths = [
                    one.opposite
                    if self.draws.random() < self.share_of_exceptions
                    else one
                    for one in found[model].strengths
                ]
            found[number] = DrawnStation(
                number=number,
                model=None if model == number else model,
                strengths=tuple(strengths),
            )
        return found

    @property
    def steps_back(self) -> tuple[int, ...]:
        """
        For each place in a family, how many places before it the model stands.
        """
        return (0, 1, 1, 3, 1)

    @cached_property
    def small(self) -> list[int]:
        """
        The numbers of the stations the smaller knowledge is about.
        """
        return list(self.stations)[: self.number_of_small_stations]

    @cached_property
    def simulated(self) -> list[int]:
        """
        The numbers of the stations that stand in the simulation; at every one something
        is known from another station.
        """
        linked = [one for one in self.small if self.stations[one].model is not None]
        return sorted(
            random.Random(
                f"chained knowledge, simulated stations of lot {self.lot_number}"
            ).sample(linked, self.number_of_simulated_stations)
        )

    def find_built_like(self, *, number: int) -> list[int]:
        """
        :param number: The number of a station.
        :return: It and every station that is built like it, directly or not.
        """
        found = [number]
        for one in self.stations.values():
            if one.model in found:
                found.append(one.number)
        return found

    def find_models(self, *, number: int) -> list[int]:
        """
        :param number: The number of a station.
        :return: It and every station it is built like, nearest first.
        """
        found = [number]
        while (model := self.stations[found[-1]].model) is not None:
            found.append(model)
        return found
