"""
Areas of possible failures, made of what each attribute may be.

Only the checker of the written entries works with them.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import Enum

from typing_extensions import Self

from exceptions import NotReadableError
from named_conditions import NamedCondition
from possible_failures import (
    AllOf,
    AllowedMembers,
    AllowedNumbers,
    AllowedValues,
    AnyOf,
    AttributeCondition,
    Condition,
)

# %% what one attribute may be


class Range(ABC):
    """
    What one attribute may be; it is never empty.
    """

    @abstractmethod
    def meet(self, *, other: Self) -> Self | None:
        """
        :param other: Another range of the same attribute.
        :return: What is in both, ``None`` for nothing.
        """

    @abstractmethod
    def leave_out(self, *, other: Self) -> list[Self]:
        """
        :param other: Another range of the same attribute.
        :return: What is in this one and not in the other, in pieces.
        """

    @classmethod
    def from_allowed(cls, *, allowed: AllowedValues) -> list[Range]:
        """
        :param allowed: What a condition allows for one attribute.
        :return: The same in pieces without gaps.
        """
        found: list[Range] = [Missing()] if allowed.may_be_missing else []
        match allowed:
            case AllowedMembers(members=members):
                return [*found, Members(members=members)] if members else found
            case AllowedNumbers(interval=interval):
                return found + [
                    Span(
                        low=part.lower,
                        high=part.upper,
                        has_low=part.left.name == "CLOSED",
                        has_high=part.right.name == "CLOSED",
                    )
                    for part in interval.simple_sets
                    if not part.is_empty()
                ]
        raise NotReadableError(text=str(allowed))


@dataclass(kw_only=True, frozen=True)
class Missing(Range):
    """
    The value is missing.
    """

    def meet(self, *, other: Range) -> Self | None:
        return self if isinstance(other, Missing) else None

    def leave_out(self, *, other: Range) -> list[Self]:
        return [] if isinstance(other, Missing) else [self]


@dataclass(kw_only=True, frozen=True)
class Members(Range):
    """
    One of a few things.
    """

    members: frozenset[Enum]
    """
    These.
    """

    def meet(self, *, other: Range) -> Self | None:
        if not isinstance(other, Members):
            return None
        both = self.members & other.members
        return Members(members=both) if both else None

    def leave_out(self, *, other: Range) -> list[Self]:
        if not isinstance(other, Members):
            return [self]
        left = self.members - other.members
        return [Members(members=left)] if left else []


@dataclass(kw_only=True, frozen=True)
class Span(Range):
    """
    Numbers without a gap.
    """

    low: float
    """
    The lower end.
    """

    high: float
    """
    The upper end.
    """

    has_low: bool
    """
    Whether the lower end is part of it.
    """

    has_high: bool
    """
    Whether the upper end is part of it.
    """

    @property
    def is_empty(self) -> bool:
        """
        Whether no number is in it.
        """
        is_point = self.low == self.high and self.has_low and self.has_high
        return self.low >= self.high and not is_point

    def meet(self, *, other: Range) -> Self | None:
        if not isinstance(other, Span):
            return None
        # A smaller second part means that the end itself is left out.
        low, no_low = max((self.low, not self.has_low), (other.low, not other.has_low))
        high, has_high = min((self.high, self.has_high), (other.high, other.has_high))
        both = Span(low=low, high=high, has_low=not no_low, has_high=has_high)
        return None if both.is_empty else both

    def leave_out(self, *, other: Range) -> list[Self]:
        if not isinstance(other, Span):
            return [self]
        endless = float("inf")
        outside = (
            Span(
                low=-endless, high=other.low, has_low=False, has_high=not other.has_low
            ),
            Span(
                low=other.high, high=endless, has_low=not other.has_high, has_high=False
            ),
        )
        met = (self.meet(other=side) for side in outside)
        return [one for one in met if one is not None]


# %% what a failure may be


@dataclass(kw_only=True, frozen=True)
class Area:
    """
    Failures for which every attribute lies in its range.
    """

    ranges: dict[str, Range] = field(default_factory=dict)
    """
    The range of each attribute that matters.
    """

    def meet(self, *, other: Area) -> Area | None:
        """
        :param other: Another area.
        :return: What is in both, ``None`` for nothing.
        """
        ranges = dict(self.ranges)
        for name, wanted in other.ranges.items():
            own = ranges.get(name)
            met = wanted if own is None else own.meet(other=wanted)
            if met is None:
                return None
            ranges[name] = met
        return Area(ranges=ranges)

    def leave_out(self, *, others: list[Area]) -> list[Area]:
        """
        :param others: Other areas.
        :return: What is in this one and in none of the others, in pieces that do not
            overlap.
        """
        left = [self]
        for other in others:
            left = [piece for one in left for piece in one.cut(other=other)]
        return left

    def cut(self, *, other: Area) -> Iterator[Area]:
        """
        :param other: Another area.
        :return: The pieces of this one outside the other.
        """
        if self.meet(other=other) is None:
            yield self
            return
        inside = dict(self.ranges)
        for name, wanted in other.ranges.items():
            own = inside.get(name)
            outside = (
                own.leave_out(other=wanted)
                if own is not None
                else self.find_outside(wanted=wanted)
            )
            for piece in outside:
                yield Area(ranges=inside | {name: piece})
            inside[name] = wanted if own is None else own.meet(other=wanted)

    @staticmethod
    def find_outside(*, wanted: Range) -> list[Range]:
        """
        :param wanted: A range of an attribute about which nothing else is known.
        :return: Everything else the attribute may be when it is not missing.
        """
        match wanted:
            case Members(members=members):
                return Members(members=frozenset(type(next(iter(members))))).leave_out(
                    other=wanted
                )
            case Span():
                endless = float("inf")
                return Span(
                    low=-endless, high=endless, has_low=False, has_high=False
                ).leave_out(other=wanted)
        raise NotReadableError(text="a rule about a value that is missing")


# %% from conditions to areas


@dataclass(kw_only=True, frozen=True)
class NamedArea:
    """
    An area together with the conclusions it needs.
    """

    area: Area = field(default_factory=Area)
    """
    What the failure itself has to be like.
    """

    needed: frozenset[NamedCondition] = frozenset()
    """
    What has to be concluded of it.
    """

    @classmethod
    def from_condition(cls, *, condition: Condition) -> list[NamedArea]:
        """
        :param condition: A condition.
        :return: Areas that together are exactly where it is true.
        """
        match condition:
            case NamedCondition():
                return [cls(needed=frozenset({condition}))]
            case AttributeCondition(attribute_name=name, allowed=allowed):
                return [
                    cls(area=Area(ranges={name: one}))
                    for one in Range.from_allowed(allowed=allowed)
                ]
            case AnyOf(parts=parts):
                return [
                    one for part in parts for one in cls.from_condition(condition=part)
                ]
            case AllOf(parts=parts):
                found = [cls()]
                for part in parts:
                    found = [
                        cls(area=area, needed=one.needed | other.needed)
                        for other in cls.from_condition(condition=part)
                        for one in found
                        for area in [one.area.meet(other=other.area)]
                        if area is not None
                    ]
                return found
        raise NotReadableError(text=str(condition))
