"""
The cases of the study: which task, what is wrong, how badly, and the chance of the draw.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np

# %% tasks and what can be wrong


class Task(StrEnum):
    """
    The two tasks.
    """

    CUP = "cup"
    DRAWER = "drawer"


class Source(StrEnum):
    """
    What a failure can come from.
    """

    CAMERA_OFF = "camera_off"
    HAND_OFF = "hand_off"
    SLIPPERY = "slippery"
    WOBBLY = "wobbly"
    PLACE_NOT_FLAT = "place_not_flat"
    BUMPED = "bumped"
    LATCHED = "latched"
    STUCK = "stuck"
    LOCKED = "locked"
    MIRRORED = "mirrored"
    OVERFULL = "overfull"
    STOOL_IN_THE_WAY = "stool_in_the_way"
    CLOSES_ITSELF = "closes_itself"

    @property
    def meaning(self) -> str:
        """
        :return: The source in words a person or a language model understands.
        """
        return {
            Source.CAMERA_OFF: "the fixed camera is out of place, so what it reports is shifted",
            Source.HAND_OFF: "the hand was knocked, so the fingers are not where the robot thinks",
            Source.SLIPPERY: "the surface the fingers hold is wet or greasy",
            Source.WOBBLY: "the robot's stand wobbles when the arm moves fast",
            Source.PLACE_NOT_FLAT: "something flat lies on the place where the cup is put",
            Source.BUMPED: "somebody bumped the cup once while the robot was reaching for it",
            Source.LATCHED: "a push latch holds the drawer until it is pushed in",
            Source.STUCK: "the drawer runs very hard",
            Source.LOCKED: "the drawer is locked with a key",
            Source.MIRRORED: "a reflection makes every camera see the cup beside its true place",
            Source.OVERFULL: "the cup is much heavier than usual",
            Source.STOOL_IN_THE_WAY: "a stool stands in the way of the drawer",
            Source.CLOSES_ITSELF: "a spring pulls the drawer shut again",
        }[self]

    @classmethod
    def told(cls, *, task: Task) -> tuple[Source, ...]:
        """
        :param task: The task.
        :return: The sources the robot knows can occur there.
        """
        return {
            Task.CUP: (
                cls.CAMERA_OFF,
                cls.HAND_OFF,
                cls.SLIPPERY,
                cls.WOBBLY,
                cls.PLACE_NOT_FLAT,
                cls.BUMPED,
            ),
            Task.DRAWER: (
                cls.CAMERA_OFF,
                cls.HAND_OFF,
                cls.SLIPPERY,
                cls.LATCHED,
                cls.STUCK,
                cls.LOCKED,
            ),
        }[task]

    @classmethod
    def untold(cls, *, task: Task) -> tuple[Source, ...]:
        """
        :param task: The task.
        :return: The sources that occur there and that no method was told about.
        """
        return {
            Task.CUP: (cls.MIRRORED, cls.OVERFULL),
            Task.DRAWER: (cls.STOOL_IN_THE_WAY, cls.CLOSES_ITSELF),
        }[task]


# %% one case


@dataclass(kw_only=True, frozen=True)
class Problem:
    """
    One thing that is wrong, and how badly.
    """

    source: Source
    """
    What is wrong.
    """

    strength: float
    """
    How badly, from 0 to 1, drawn evenly.
    """

    direction: float
    """
    The direction it acts in, in radians, where it has one.
    """

    def scaled(self, *, weakest: float, strongest: float) -> float:
        """
        :param weakest: The value at strength 0.
        :param strongest: The value at strength 1.
        :return: The physical value, spaced evenly in the logarithm.
        """
        return float(weakest * (strongest / weakest) ** self.strength)


@dataclass(kw_only=True, frozen=True)
class Case:
    """
    Everything that decides one case but what the robot does.
    """

    identifier: str
    """
    The name of the case, which says nothing about what is wrong.
    """

    task: Task
    """
    The task.
    """

    seed: int
    """
    The seed of the scene and of the sensor noise.
    """

    problems: tuple[Problem, ...]
    """
    What is wrong.
    """

    damage_limit: float
    """
    The force in newtons at which the cup is crushed or the handle comes off.
    """

    def find_problem(self, *, source: Source) -> Problem | None:
        """
        :param source: A source.
        :return: The problem of this case from it, None if there is none.
        """
        return next((item for item in self.problems if item.source is source), None)

    @property
    def sources(self) -> tuple[Source, ...]:
        """
        :return: The true sources of this case.
        """
        return tuple(problem.source for problem in self.problems)


# %% drawing cases


@dataclass(kw_only=True)
class CaseDrawer:
    """
    Draws cases without end; which of them fail is only known once they are simulated.
    """

    task: Task
    """
    The task.
    """

    seed: int
    """
    The seed of the draw.
    """

    prefix: str
    """
    The start of every identifier.
    """

    weakest_damage_limit: dict[Task, float] = field(
        default_factory=lambda: {Task.CUP: 14.0, Task.DRAWER: 60.0}
    )
    """
    The weakest cup or handle, in newtons.
    """

    strongest_damage_limit: dict[Task, float] = field(
        default_factory=lambda: {Task.CUP: 60.0, Task.DRAWER: 222.0}
    )
    """
    The strongest cup or handle, in newtons.
    """

    def draw(self, *, sources: tuple[Source, ...], attempt: int) -> Case:
        """
        :param sources: What is to be wrong.
        :param attempt: The how-manieth case with these sources it is.
        :return: The case.
        """
        entropy = [self.seed, *(ord(letter) for letter in "+".join(sources)), attempt]
        generator = np.random.default_rng(entropy)
        lowest = self.weakest_damage_limit[self.task]
        highest = self.strongest_damage_limit[self.task]
        return Case(
            identifier=f"{self.prefix}{generator.integers(16**6):06x}",
            task=self.task,
            seed=int(generator.integers(2**31 - 1)),
            problems=tuple(
                Problem(
                    source=source,
                    strength=float(generator.uniform()),
                    direction=float(generator.uniform(0, 2 * np.pi)),
                )
                for source in sources
            ),
            damage_limit=float(lowest * (highest / lowest) ** generator.uniform()),
        )
