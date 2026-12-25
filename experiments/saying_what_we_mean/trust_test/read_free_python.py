"""
Reads the Python checks of the first check, which use the facts of a kitchen in any way
Python allows instead of a small set of relations.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

from checks import allowed_builtins
from conditions import Amount, Condition, Fact, FactHolds, Relation
from krrood.patterns.called_positionally import called_positionally
from read_python import (
    CannotBeRead,
    Connectives,
    UnknownAmount,
    UnknownTruth,
    Ways,
    compile_for_stand_ins,
)
from situation import Situation

# %% stand-ins for the facts of one thing or place


@dataclass(kw_only=True, eq=False)
class UnknownNames:
    """
    Stands for a list of names of which it is not known which are in it.
    """

    relation: Relation
    """
    What it means for a name to be in it.
    """

    subject: str
    """
    The thing it belongs to.
    """

    candidates: list[str]
    """
    The names that can be in it.
    """

    ways: Ways
    """
    Answers whether a name is in it.
    """

    def __contains__(self, name: str) -> bool:
        if name not in self.candidates:
            return False
        fact = Fact(relation=self.relation, subject=self.subject, other=name)
        return self.ways.decide(condition=FactHolds(fact=fact))

    def __iter__(self) -> Iterator[str]:
        return (name for name in self.candidates if name in self)

    def __bool__(self) -> bool:
        return any(True for _ in self)

    def __len__(self) -> int:
        return sum(1 for _ in self)


@dataclass(kw_only=True, eq=False)
class UnknownNumbers(Mapping):
    """
    Stands for numbers by name, of which only the names are known.
    """

    relation: Relation
    """
    What the numbers measure.
    """

    subject: str
    """
    The thing or place they belong to.
    """

    names: list[str]
    """
    The names.
    """

    ways: Ways
    """
    Handed to the stand-ins.
    """

    def __getitem__(self, name: str) -> UnknownAmount:
        if name not in self.names:
            raise KeyError(name)
        fact = Fact(relation=self.relation, subject=self.subject, other=name)
        return UnknownAmount(amount=Amount(shares=((fact, 1.0),)), ways=self.ways)

    def __iter__(self) -> Iterator[str]:
        return iter(self.names)

    def __len__(self) -> int:
        return len(self.names)


@dataclass(kw_only=True, eq=False)
class UnknownObject:
    """
    Stands for a thing or a place of which only the name and the size are known.
    """

    name: str
    """
    Its name.
    """

    ways: Ways
    """
    Handed to the stand-ins.
    """

    radius: float = 0.0
    """
    Its size, which does not change.
    """

    touching: UnknownNames | None = None
    """
    What it touches.
    """

    inside: UnknownNames | None = None
    """
    Where it is in.
    """

    gap_to: UnknownNumbers | None = None
    """
    Its distance to everything else.
    """

    centre_distance_to: UnknownNumbers | None = None
    """
    The distance between its centre and that of every other thing.
    """

    openings: UnknownNumbers | None = None
    """
    How far its doors are open.
    """

    def _measured_(self, *, relation: Relation) -> UnknownAmount:
        """
        :param relation: A measure of a single thing.
        :return: The stand-in for its number.
        """
        fact = Fact(relation=relation, subject=self.name)
        return UnknownAmount(amount=Amount(shares=((fact, 1.0),)), ways=self.ways)

    @property
    def height_above_floor(self) -> UnknownAmount:
        """
        :return: How high it is.
        """
        return self._measured_(relation=Relation.HEIGHT)

    @property
    def tilt(self) -> UnknownAmount:
        """
        :return: How far it is tipped.
        """
        return self._measured_(relation=Relation.TILT)

    @property
    def moved(self) -> UnknownAmount:
        """
        :return: How far it is from where it was.
        """
        return self._measured_(relation=Relation.MOVED)

    @property
    def x(self) -> float:
        """
        :raises CannotBeRead: Always, since the common form has no coordinates.
        """
        raise CannotBeRead(reason="it calculates with coordinates")

    y = x


# %% the kitchen


@dataclass(kw_only=True)
class UnknownSituation:
    """
    Stands for the kitchen after the work.
    """

    start: Situation
    """
    The kitchen before the work.
    """

    candidates: dict[Relation, list[str]]
    """
    The names that can turn up as touched and as entered.
    """

    ways: Ways
    """
    Handed to the stand-ins.
    """

    things: list[UnknownObject] = field(init=False)
    """
    The movable things.
    """

    places: list[UnknownObject] = field(init=False)
    """
    The furniture.
    """

    def __post_init__(self):
        self.things = [
            UnknownObject(
                name=thing.name,
                ways=self.ways,
                radius=thing.radius,
                touching=self._names_(
                    relation=Relation.IS_TOUCHING, subject=thing.name
                ),
                inside=self._names_(relation=Relation.IS_INSIDE, subject=thing.name),
                gap_to=self._numbers_(
                    relation=Relation.GAP, subject=thing.name, names=thing.gap_to
                ),
                centre_distance_to=self._numbers_(
                    relation=Relation.CENTRE_DISTANCE,
                    subject=thing.name,
                    names=thing.centre_distance_to,
                ),
            )
            for thing in self.start.things
        ]
        self.places = [
            UnknownObject(
                name=place.name,
                ways=self.ways,
                openings=self._numbers_(
                    relation=Relation.OPENING, subject=place.name, names=place.openings
                ),
            )
            for place in self.start.places
        ]

    def _names_(self, *, relation: Relation, subject: str) -> UnknownNames:
        """
        :param relation: What it means for a name to be in the list.
        :param subject: The thing the list belongs to.
        :return: The stand-in for the list.
        """
        names = [name for name in self.candidates[relation] if name != subject]
        return UnknownNames(
            relation=relation, subject=subject, candidates=names, ways=self.ways
        )

    def _numbers_(
        self, *, relation: Relation, subject: str, names: dict[str, float]
    ) -> UnknownNumbers:
        """
        :param relation: What the numbers measure.
        :param subject: What they belong to.
        :param names: The names they are kept under.
        :return: The stand-in for the numbers.
        """
        return UnknownNumbers(
            relation=relation, subject=subject, names=list(names), ways=self.ways
        )

    @called_positionally
    def thing(self, name: str) -> UnknownObject:
        """
        :param name: The name of a thing.
        :return: That thing.
        """
        return next(thing for thing in self.things if thing.name == name)

    @called_positionally
    def place(self, name: str) -> UnknownObject:
        """
        :param name: The name of a place.
        :return: That place.
        """
        return next(place for place in self.places if place.name == name)


# %% reading a check


def read_free_python(
    *, code: str, start: Situation, seen: list[Situation]
) -> Condition:
    """
    :param code: The source code of the check.
    :param start: The kitchen before the work.
    :param seen: Kitchens after the work, for the names that can turn up in them.
    :return: When the check holds.
    """
    ways = Ways()
    everything = [thing for kitchen in (start, *seen) for thing in kitchen.things]
    candidates = {
        Relation.IS_TOUCHING: sorted(
            {name for thing in everything for name in thing.touching}
        ),
        Relation.IS_INSIDE: sorted(
            {name for thing in everything for name in thing.inside}
        ),
    }
    connectives = Connectives(ways=ways)
    space = {
        "__builtins__": allowed_builtins(),
        "math": math,
        **connectives.names(),
    }
    exec(compile_for_stand_ins(code=code), space)
    return ways.follow_all(
        run=lambda: space["is_done"](
            start,
            UnknownSituation(start=start, candidates=candidates, ways=ways),
        )
    )
