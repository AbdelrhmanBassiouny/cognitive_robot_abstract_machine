"""
A small case type with every kind of attribute a condition can read: numbers, texts,
truth values and enum members, some of which can be missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, StrEnum


class Ending(StrEnum):
    """
    How a try to grasp ended.
    """

    TOUCHED = "touched something"
    """
    The hand touched something on its way.
    """

    SLIPPED = "slipped"
    """
    The object slid out of the fingers.
    """

    HELD = "held"
    """
    The object stayed between the fingers.
    """


class Remedy(Enum):
    """
    What to change for the next try.
    """

    LOOK_AGAIN = 1
    """
    Look at the object from close by.
    """

    SQUEEZE = 2
    """
    Close the fingers with more force.
    """

    SLOW_DOWN = 3
    """
    Move the arm slowly.
    """


@dataclass(kw_only=True)
class Place:
    """
    Where an object can stand.
    """

    shelf_number: int
    """
    The number of the shelf.
    """


@dataclass(kw_only=True)
class GraspReport:
    """
    What a robot felt during one try to grasp something.
    """

    ending: Ending
    """
    How the try ended.
    """

    opening: float
    """
    How far the fingers were open at the end, in millimetres.
    """

    tries: int
    """
    How often it was tried before.
    """

    object_name: str
    """
    What was grasped.
    """

    was_dark: bool
    """
    Whether the light was off.
    """

    load: float | None = None
    """
    The weight felt after lifting in newtons,
    missing when nothing was lifted.
    """

    warned: bool | None = None
    """
    Whether a person gave a warning, missing when nobody was there.
    """

    place: Place = field(default_factory=lambda: Place(shelf_number=1))
    """
    Where the object stood, which a condition cannot compare.
    """

    true_cause: str = "unknown"
    """
    What really went wrong, which the robot must never see.
    """

    remedy: Remedy | None = None
    """
    The change that helps, which the rules conclude.
    """
