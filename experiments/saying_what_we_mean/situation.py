"""
What is known about a kitchen at one moment: the facts every way of writing a goal
reads.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path

# %% facts


class Dish(StrEnum):
    """
    Things that are of no use upside down.
    """

    BOWL = "bowl"
    CUP = "cup"
    MUG = "mug"
    PLATE = "plate"
    PAN = "pan"
    POT = "pot"


@dataclass(kw_only=True, eq=False)
class Thing:
    """
    A movable object.
    """

    name: str
    """
    Its everyday name, numbered where a kitchen has several of a kind.
    """

    x: float
    """
    Where its centre is, in metres.
    """

    y: float
    """
    Where its centre is, in metres.
    """

    height_above_floor: float
    """
    How high its lowest point is above the floor, in metres.
    """

    radius: float
    """
    Half the diagonal of its footprint when it stands upright, in metres.
    """

    tilt: float
    """
    How far it is tipped from the way it stood at the start, in degrees; 180 is upside
    down.
    """

    touching: list[str]
    """
    The names of the things and places it touches.
    """

    inside: list[str]
    """
    The names of the enclosed places all of it is in, such as a shelf or a basin.
    """

    gap_to: dict[str, float]
    """
    The free distance between its bounding box and that of each other thing and place,
    in metres.
    """

    centre_distance_to: dict[str, float]
    """
    The horizontal distance between its centre and that of each other thing, in metres.
    """

    moved: float
    """
    How far it is from where it was at the start, in metres.
    """


@dataclass(kw_only=True, eq=False)
class Place:
    """
    A fixed piece of furniture or a machine.
    """

    name: str
    """
    Its name.
    """

    openings: dict[str, float]
    """
    By the name of a door or drawer, how far it is open, from 0 for shut to 1 for fully
    open.
    """


@dataclass(kw_only=True, eq=False)
class Situation:
    """
    A kitchen at one moment, after everything came to rest.
    """

    things: list[Thing]
    """
    The movable objects.
    """

    places: list[Place]
    """
    The furniture and machines the task is about.
    """

    def thing(self, name: str) -> Thing:
        """
        :param name: The name of a thing.
        :return: That thing.
        """
        return next(thing for thing in self.things if thing.name == name)

    def place(self, name: str) -> Place:
        """
        :param name: The name of a place.
        :return: That place.
        """
        return next(place for place in self.places if place.name == name)

    @classmethod
    def from_json(cls, data: dict) -> Situation:
        """
        :param data: What :meth:`to_json` returned.
        :return: The situation.
        """
        return cls(
            things=[Thing(**thing) for thing in data["things"]],
            places=[Place(**place) for place in data["places"]],
        )

    def to_json(self) -> dict:
        """
        :return: The situation as plain data.
        """
        return asdict(self)

    def is_close_to(self, other: Situation, *, tolerance: float = 0.002) -> bool:
        """
        :param other: Another kitchen.
        :param tolerance: How far a thing may be off, in metres.
        :return: Whether both hold the same things in the same places.
        """
        mine, theirs = (
            {
                thing.name: (thing.x, thing.y, thing.height_above_floor, thing.radius)
                for thing in situation.things
            }
            for situation in (self, other)
        )
        return mine.keys() == theirs.keys() and all(
            abs(a - b) <= tolerance
            for name in mine
            for a, b in zip(mine[name], theirs[name], strict=True)
        )

    def mishaps(self) -> list[str]:
        """
        :return: What went wrong by a fixed rule, whatever a check says: a thing on the
            floor, or a dish upside down.
        """
        found = []
        for thing in self.things:
            is_dish = any(dish in thing.name.split() for dish in Dish)
            if "floor" in thing.touching:
                found.append(f"{thing.name} is on the floor")
            elif is_dish and thing.tilt > 100:
                found.append(f"{thing.name} is upside down")
        return found

    def describe(self) -> str:
        """
        :return: The situation as text, one line for each thing and place.
        """
        lines = [
            json.dumps(asdict(entry), ensure_ascii=False)
            for entry in (*self.things, *self.places)
        ]
        return "\n".join(lines)


# %% end states


@dataclass(kw_only=True)
class EndState:
    """
    A situation physics made, with the verdict of the benchmark's own check.
    """

    name: str
    """
    How it was made, in words.

    Never shown to a method.
    """

    kind: str
    """
    The group of variations it belongs to.

    Never shown to a method.
    """

    situation: Situation
    """
    What is known about it.
    """

    accepted: bool
    """
    Whether the benchmark's own check calls the task done.

    Never shown to a method.
    """

    simulator_positions: list[float] = field(default_factory=list)
    """
    The simulator's joint positions, to draw it later.
    """

    @classmethod
    def from_json(cls, data: dict) -> EndState:
        """
        :param data: The plain data of an end state.
        :return: The end state.
        """
        return cls(**data | {"situation": Situation.from_json(data["situation"])})


@dataclass(kw_only=True)
class TaskStates:
    """
    A task in one kitchen with its end states.
    """

    task: str
    """
    The name of the benchmark's class.
    """

    seed: int
    """
    The seed that drew the kitchen and its objects.
    """

    instruction: str
    """
    The benchmark's instruction.
    """

    start: Situation
    """
    The kitchen before anything was done.
    """

    end_states: list[EndState]
    """
    The end states.
    """

    names: dict[str, str] = field(default_factory=dict)
    """
    The everyday name of each thing and place, by the benchmark's name.
    """

    check: str = ""
    """
    The source code of the benchmark's own check.

    Never shown to a method, except to the one that measures how well a perfectly told
    method does.
    """

    failures: list[str] = field(default_factory=list)
    """
    The end states that could not be made, with the reason.
    """

    @property
    def title(self) -> str:
        """
        :return: The task's name as words: the shortest wording its authors gave it.
        """
        spaced = "".join(
            f" {letter.lower()}" if letter.isupper() else letter for letter in self.task
        )
        return spaced.strip().capitalize() + "."

    @classmethod
    def load(cls, path: Path) -> TaskStates:
        """
        :param path: The file :meth:`save` wrote.
        :return: The task's states.
        """
        data = json.loads(path.read_text())
        data["start"] = Situation.from_json(data["start"])
        data["end_states"] = [EndState.from_json(state) for state in data["end_states"]]
        return cls(**data)

    def save(self, path: Path) -> None:
        """
        :param path: The file to write.
        """
        path.write_text(json.dumps(asdict(self), indent=1) + "\n")
