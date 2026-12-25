"""
What an entry can say, before anybody finds words for it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from functools import cached_property

from typing_extensions import Self

from entries import Limit
from failures import Colour, Ending, ObjectKind, Plan

# %% what holds of the objects of a station


class CodeWord(StrEnum):
    """
    The names that conclusions get, which tell nothing about what they stand for.
    """

    ACORN = "acorn"
    ANCHOR = "anchor"
    BADGER = "badger"
    BASIL = "basil"
    CANYON = "canyon"
    CEDAR = "cedar"
    CLOVER = "clover"
    COMET = "comet"
    CORAL = "coral"
    DELTA = "delta"
    ELDER = "elder"
    FALCON = "falcon"
    FERN = "fern"
    FLINT = "flint"
    GINGER = "ginger"
    GLACIER = "glacier"
    HARBOUR = "harbour"
    HAZEL = "hazel"
    HERON = "heron"
    IVORY = "ivory"
    JASPER = "jasper"
    JUNIPER = "juniper"
    LAGOON = "lagoon"
    LANTERN = "lantern"
    LOTUS = "lotus"
    MAPLE = "maple"
    MARBLE = "marble"
    MEADOW = "meadow"
    NUTMEG = "nutmeg"
    ORCHID = "orchid"
    OTTER = "otter"
    PEBBLE = "pebble"
    QUARTZ = "quartz"
    RAVEN = "raven"
    SAFFRON = "saffron"
    SPRUCE = "spruce"
    THISTLE = "thistle"
    TUNDRA = "tundra"
    WALNUT = "walnut"
    WILLOW = "willow"


@dataclass(kw_only=True, frozen=True)
class Strength:
    """
    Whether the objects of one kind and colour bear the harder squeeze or pull.
    """

    kind: ObjectKind
    """
    What they are.
    """

    colour: Colour
    """
    Their colour.
    """

    bears: bool
    """
    Whether they bear it; otherwise they break from it.
    """

    @property
    def opposite(self) -> Self:
        """
        The other statement about the same objects.
        """
        return replace(self, bears=not self.bears)

    @staticmethod
    def is_tested_by(*, plan: Plan, kind: ObjectKind) -> bool:
        """
        :param plan: A plan.
        :param kind: What it is carried out on.
        :return: Whether the plan breaks an object that does not bear it.
        """
        part = "SQUEEZE" if kind is ObjectKind.CUP else "PULL_HARDER"
        return part in plan.name


# %% when a rule applies


@dataclass(kw_only=True, frozen=True)
class Conditions:
    """
    Everything that has to be true for a rule to apply.
    """

    kind: ObjectKind | None = None
    """
    What stands before the robot, ``None`` for anything.
    """

    ending: Ending | None = None
    """
    How the try ended, ``None`` for any ending.
    """

    colours: tuple[Colour, ...] = ()
    """
    The colours the object may have, none for all colours.
    """

    limits: tuple[Limit, ...] = ()
    """
    The limits the measurements keep to.
    """

    words: tuple[CodeWord, ...] = ()
    """
    The named conclusions that hold.
    """

    bears: bool | None = None
    """
    Whether the object has to bear the harder squeeze or pull, ``None`` when it does not
    matter.
    """


# %% what an entry says


@dataclass(kw_only=True, frozen=True)
class Statement:
    """
    What one entry says about one station or about all of them.
    """

    station: int | None
    """
    The station, ``None`` for all.
    """

    @property
    def strengths(self) -> tuple[Strength, ...]:
        """
        What it says about the strength of objects, exceptions left out.
        """
        return ()


@dataclass(kw_only=True, frozen=True)
class StrengthStatement(Statement):
    """
    How strong some objects of a station are.
    """

    strength: Strength
    """
    The strength.
    """

    @property
    def strengths(self) -> tuple[Strength, ...]:
        """
        The one strength that is stated.
        """
        return (self.strength,)


@dataclass(kw_only=True, frozen=True)
class LinkStatement(Statement):
    """
    A station is built like another one, perhaps with exceptions.
    """

    model: int
    """
    The other station.
    """

    exceptions: tuple[Strength, ...] = ()
    """
    What does not hold as it does there.
    """


@dataclass(kw_only=True, frozen=True)
class RuleStatement(Statement):
    """
    What follows when some conditions are true.
    """

    conditions: Conditions
    """
    When it applies.
    """

    conclusion: CodeWord | Plan
    """
    The name such a failure gets, or what to do.
    """

    strength: Strength | None = None
    """
    What the entry says beside the rule about the strength of the objects.
    """

    @property
    def strengths(self) -> tuple[Strength, ...]:
        """
        The strength that is stated beside the rule, if any.
        """
        return (self.strength,) if self.strength else ()


@dataclass(kw_only=True, frozen=True)
class ExceptionStatement(Statement):
    """
    When a failure does not get a name although a rule gives it.
    """

    conditions: Conditions
    """
    When it applies; it uses no named conclusion.
    """

    word: CodeWord
    """
    The name that is taken back.
    """


# %% everything that is said


@dataclass(kw_only=True)
class Statements:
    """
    What all entries say, by the numbers of the entries.
    """

    by_number: dict[int, Statement]
    """
    The statements.
    """

    def without(self, *, number: int) -> Statements:
        """
        :param number: The number of an entry.
        :return: Everything else.
        """
        others = {one: said for one, said in self.by_number.items() if one != number}
        return Statements(by_number=others)

    def only(self, *, numbers: set[int]) -> Statements:
        """
        :param numbers: The numbers of some entries.
        :return: What these say.
        """
        return Statements(
            by_number={one: self.by_number[one] for one in sorted(numbers)}
        )

    @cached_property
    def by_station(self) -> dict[int | None, list[int]]:
        """
        The numbers of the entries about each station; those about all are at ``None``.
        """
        found: dict[int | None, list[int]] = {}
        for number, said in self.by_number.items():
            found.setdefault(said.station, []).append(number)
        return found

    @cached_property
    def links(self) -> dict[int, int]:
        """
        For every station that is built like another one, the number of the entry that
        says so.
        """
        return {
            said.station: number
            for number, said in self.by_number.items()
            if isinstance(said, LinkStatement)
        }

    @cached_property
    def stations(self) -> list[int]:
        """
        Every station that is mentioned.
        """
        models = {
            said.model
            for said in self.by_number.values()
            if isinstance(said, LinkStatement)
        }
        return sorted(models | {one for one in self.by_station if one is not None})

    def follow_links(self, *, station: int) -> list[tuple[int, tuple[int, ...]]]:
        """
        :param station: A station.
        :return: The station and those it is built like, nearest first, each with the
            entries that lead there.
        """
        reached: list[tuple[int, tuple[int, ...]]] = [(station, ())]
        while reached[-1][0] in self.links:
            here, way = reached[-1]
            link = self.links[here]
            model = self.by_number[link].model
            if model in {one for one, _ in reached}:
                break
            reached.append((model, (*way, link)))
        return reached
