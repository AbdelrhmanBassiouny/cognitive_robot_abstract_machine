"""
Simple programs that look for faults without following what the entries mean.

They tell whether a fault that needs three or four entries can also be found without
putting these entries together. They get the entries already understood, which makes it
easier for them than for anybody who has to read.
"""

from __future__ import annotations

import itertools
import random
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cached_property

from typing_extensions import override

from answers import Alarm, FaultKind
from entries import Limit
from failures import Plan
from statements import (
    Conditions,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Statements,
    Strength,
    StrengthStatement,
)
from truth import Truth

# %% what a trick is


@dataclass(kw_only=True, frozen=True)
class Suspicion:
    """
    Two entries that look as if they clashed.
    """

    kind: FaultKind
    """
    What could be wrong.
    """

    entries: frozenset[int]
    """
    The entries.
    """

    strength: float
    """
    How suspicious they are.
    """


@dataclass(kw_only=True)
class Trick(ABC):
    """
    Raises alarms by looking at two entries at a time.
    """

    said: Statements
    """
    What the entries say.
    """

    draws: random.Random = field(default_factory=lambda: random.Random(0))
    """
    Decides between suspicions of the same strength.
    """

    @property
    @abstractmethod
    def description(self) -> str:
        """
        What it does, in one sentence.
        """

    @abstractmethod
    def find_suspicions(self) -> Iterator[Suspicion]:
        """
        :return: Every pair that looks suspicious.
        """

    @cached_property
    def suspicions(self) -> list[Suspicion]:
        """
        Every pair that looks suspicious.
        """
        return list(self.find_suspicions())

    def raise_alarms(self, *, most: int | None = None) -> list[Alarm]:
        """
        :param most: How many alarms are raised at most, ``None`` for no limit.
        :return: One alarm for each suspicion, the strongest first; those of the same
            strength come in another order each time.
        """
        found = list(self.suspicions)
        self.draws.shuffle(found)
        found.sort(key=lambda one: -one.strength)
        return [Alarm(kind=one.kind, entries=one.entries) for one in found[:most]]

    # %% comparing two entries by their words

    @staticmethod
    def find_strengths(*, said: Statement) -> list[Strength]:
        """
        :param said: What an entry says.
        :return: Every strength it mentions, exceptions of a link included.
        """
        exceptions = said.exceptions if isinstance(said, LinkStatement) else ()
        return [*said.strengths, *exceptions]

    @staticmethod
    def find_conditions(*, said: Statement) -> Conditions:
        """
        :param said: What an entry says.
        :return: Its conditions, none for a fact or a link.
        """
        if isinstance(said, (RuleStatement, ExceptionStatement)):
            return said.conditions
        return Conditions()

    @staticmethod
    def find_words(*, said: Statement) -> set[str]:
        """
        :param said: What an entry says.
        :return: Every name it mentions.
        """
        match said:
            case ExceptionStatement(word=word):
                return {word}
            case RuleStatement(conditions=conditions, conclusion=conclusion):
                own = set() if isinstance(conclusion, Plan) else {conclusion}
                return own | set(conditions.words)
        return set()

    def compare(self, *, one: Statement, other: Statement) -> FaultKind | None:
        """
        :param one: What an entry says.
        :param other: What another one says.
        :return: How they seem to clash when only their own words count, ``None`` when
            they do not.
        """
        if any(
            first == second.opposite
            for first in self.find_strengths(said=one)
            for second in self.find_strengths(said=other)
        ):
            return FaultKind.CONTRADICTION
        if self.is_forbidden(rule=one, fact=other) or self.is_forbidden(
            rule=other, fact=one
        ):
            return FaultKind.FORBIDDEN
        match one, other:
            case (
                RuleStatement(conditions=first, conclusion=Plan() as plan),
                RuleStatement(conditions=second, conclusion=Plan() as other_plan),
            ):
                can_meet = self.can_meet(one=first, other=second)
                is_clash = plan is not other_plan and can_meet
                return FaultKind.CONTRADICTION if is_clash else None
            case (
                ExceptionStatement(word=word),
                RuleStatement(conclusion=conclusion),
            ) | (
                RuleStatement(conclusion=conclusion),
                ExceptionStatement(word=word),
            ) if word == conclusion:
                return FaultKind.COVERED
        first, second = (
            self.find_conditions(said=item).limits for item in (one, other)
        )
        if any(not a.leaves_room_beside(other=b) for a in first for b in second):
            return FaultKind.NEVER_APPLIES
        return None

    @staticmethod
    def is_forbidden(*, rule: Statement, fact: Statement) -> bool:
        """
        :param rule: What an entry says.
        :param fact: What another one says.
        :return: Whether the first asks for something that breaks what the second calls
            weak.
        """
        if not isinstance(rule, RuleStatement) or not isinstance(rule.conclusion, Plan):
            return False
        conditions = rule.conditions
        return conditions.bears is None and any(
            not one.bears
            and one.kind is conditions.kind
            and one.colour in conditions.colours
            and Strength.is_tested_by(plan=rule.conclusion, kind=one.kind)
            for one in Trick.find_strengths(said=fact)
        )

    @staticmethod
    def can_meet(*, one: Conditions, other: Conditions) -> bool:
        """
        :param one: Some conditions.
        :param other: Other conditions.
        :return: Whether both can be true when names and strengths are not looked at.
        """
        return (
            one.kind is other.kind
            and one.ending is other.ending
            and (
                not one.colours
                or not other.colours
                or bool(set(one.colours) & set(other.colours))
            )
            and all(
                a.leaves_room_beside(other=b) for a in one.limits for b in other.limits
            )
        )

    @staticmethod
    def find_nearest(*, one: Statement, other: Statement) -> float:
        """
        :param one: What an entry says.
        :param other: What another one says.
        :return: How near two of their limits on the same measurement are to each other,
            1 for the same bound and 0 when they have no measurement in common.
        """
        limits: list[tuple[Limit, Limit]] = [
            (a, b)
            for a in Trick.find_conditions(said=one).limits
            for b in Trick.find_conditions(said=other).limits
            if a.attribute_name == b.attribute_name
        ]
        return max((1 / (1 + abs(a.bound - b.bound)) for a, b in limits), default=0.0)


# %% the tricks


@dataclass(kw_only=True)
class EveryPairTrick(Trick):
    """
    Works out for every two entries whether they alone are a fault.
    """

    @property
    def description(self) -> str:
        return "every two entries by themselves, with their full meaning"

    def find_suspicions(self) -> Iterator[Suspicion]:
        for one, other in self.find_pairs():
            pair = {one: self.said.by_number[one], other: self.said.by_number[other]}
            for fault in Truth(said=Statements(by_number=pair)).find_everything():
                yield Suspicion(
                    kind=fault.kind,
                    entries=frozenset(fault.entries),
                    strength=1.0,
                )

    def find_pairs(self) -> Iterator[tuple[int, int]]:
        """
        :return: Every two entries that can have to do with each other; two about
            stations of which none is built like the other cannot.
        """
        everywhere = self.said.by_station.get(None, [])
        yield from itertools.combinations(everywhere, 2)
        for station in self.said.stations:
            own = self.said.by_station.get(station, [])
            yield from itertools.product(own, everywhere)
            yield from itertools.combinations(own, 2)
            if station in self.said.links:
                link = self.said.links[station]
                model = self.said.by_number[link].model
                others = self.said.by_station.get(model, [])
                yield from ((link, other) for other in others)


@dataclass(kw_only=True)
class SameStationTrick(Trick):
    """
    Sorts the entries by station and compares the words of those that lie together.
    """

    @property
    def description(self) -> str:
        return "sort by station, then compare the words of every two entries there"

    @property
    def groups(self) -> list[list[int]]:
        """
        The stations whose entries lie together.
        """
        return [[station] for station in self.said.stations]

    @override
    def find_suspicions(self) -> Iterator[Suspicion]:
        everywhere = self.said.by_station.get(None, [])
        for group in self.groups:
            own = [
                number
                for station in group
                for number in self.said.by_station.get(station, [])
            ]
            for one, other in itertools.combinations([*own, *everywhere], 2):
                first, second = self.said.by_number[one], self.said.by_number[other]
                kind = self.compare(one=first, other=second)
                if kind is not None and not {one, other} <= set(everywhere):
                    shared = self.find_words(said=first) & self.find_words(said=second)
                    yield Suspicion(
                        kind=kind,
                        entries=frozenset({one, other}),
                        strength=len(shared)
                        + self.find_nearest(one=first, other=second),
                    )


@dataclass(kw_only=True)
class SameFamilyTrick(SameStationTrick):
    """
    Sorts the entries by family, that is by all stations that links connect, without
    asking who is built like whom, and compares the words of those that lie together.
    """

    @property
    def description(self) -> str:
        """
        As :attr:`SameStationTrick.description`.
        """
        return "sort by family of stations, then compare the words of every two entries"

    @property
    def groups(self) -> list[list[int]]:
        """
        As :attr:`SameStationTrick.groups`, each family one group.
        """
        families: dict[int, list[int]] = {}
        for station in self.said.stations:
            first = station
            while first in self.said.links:
                first = self.said.by_number[self.said.links[first]].model
            families.setdefault(first, []).append(station)
        return list(families.values())


@dataclass(kw_only=True)
class OppositeFactsTrick(SameFamilyTrick):
    """
    As :class:`SameFamilyTrick`, only for what an object bears: opposite facts, and a
    hard plan for something that is weak at another station of the family.
    """

    @property
    def description(self) -> str:
        """
        As :attr:`SameStationTrick.description`.
        """
        return "sort by family, then look only at facts that do not fit together"

    def find_suspicions(self) -> Iterator[Suspicion]:
        """
        As :meth:`SameStationTrick.find_suspicions`, only with a fact among the two.
        """
        for suspicion in super().find_suspicions():
            if any(
                isinstance(self.said.by_number[one], StrengthStatement)
                for one in suspicion.entries
            ) and not any(
                isinstance(self.said.by_number[one], LinkStatement)
                for one in suspicion.entries
            ):
                yield suspicion


@dataclass(kw_only=True)
class SharedNameTrick(Trick):
    """
    Searches for two entries that mention the same name, wherever they hold.
    """

    @property
    def description(self) -> str:
        return "search for a shared name anywhere, those with near limits first"

    def find_suspicions(self) -> Iterator[Suspicion]:
        by_word: dict[str, list[int]] = {}
        for number, said in self.said.by_number.items():
            for word in self.find_words(said=said):
                by_word.setdefault(word, []).append(number)
        seen: set[frozenset[int]] = set()
        for numbers in by_word.values():
            for one, other in itertools.combinations(numbers, 2):
                first, second = self.said.by_number[one], self.said.by_number[other]
                kind = self.compare(one=first, other=second)
                entries = frozenset({one, other})
                if kind is None or entries in seen:
                    continue
                seen.add(entries)
                yield Suspicion(
                    kind=kind,
                    entries=entries,
                    strength=self.find_nearest(one=first, other=second),
                )


@dataclass(kw_only=True)
class OppositeWordsTrick(Trick):
    """
    Compares the words of all entries, wherever they hold.
    """

    @property
    def description(self) -> str:
        return "compare the words of every two entries anywhere"

    def find_suspicions(self) -> Iterator[Suspicion]:
        for (one, first), (other, second) in itertools.combinations(
            self.said.by_number.items(), 2
        ):
            kind = self.compare(one=first, other=second)
            if kind is not None:
                yield Suspicion(
                    kind=kind,
                    entries=frozenset({one, other}),
                    strength=float(first.station == second.station)
                    + self.find_nearest(one=first, other=second),
                )


# %% programs that follow a part of the meaning


@dataclass(kw_only=True)
class PartlyFollowing(Trick, ABC):
    """
    Follows one kind of connection rightly and does not know the other one.
    """

    @property
    @abstractmethod
    def known(self) -> dict[int, Statement]:
        """
        The entries it understands.
        """

    @override
    def find_suspicions(self) -> Iterator[Suspicion]:
        for fault in Truth(said=Statements(by_number=self.known)).find_faults():
            yield Suspicion(
                kind=fault.kind, entries=fault.entries, strength=-fault.depth
            )


@dataclass(kw_only=True)
class OnlyLinks(PartlyFollowing):
    """
    Follows the links between stations and leaves out everything with a name.
    """

    @property
    def description(self) -> str:
        return "follow the links between stations, no names"

    @property
    def known(self) -> dict[int, Statement]:
        return {
            number: said
            for number, said in self.said.by_number.items()
            if not self.find_words(said=said)
        }


@dataclass(kw_only=True)
class OnlyNames(PartlyFollowing):
    """
    Follows the names at each station and leaves out the links.
    """

    @property
    def description(self) -> str:
        return "follow the names at each station, no links"

    @property
    def known(self) -> dict[int, Statement]:
        return {
            number: said
            for number, said in self.said.by_number.items()
            if not isinstance(said, LinkStatement)
        }
