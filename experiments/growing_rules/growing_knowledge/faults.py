"""
Finds faults that follow from the entries themselves, for all possible failures at once.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property

from typing_extensions import Any, Self

from entries import Demand
from failures import Colour, Failure, ObjectKind, Plan
from possible_failures import (
    AllOf,
    AllowedValues,
    AnyOf,
    AttributeCondition,
    Condition,
    FailureShape,
    PossibleFailures,
)

# %% what is reported


class FaultKind(StrEnum):
    """
    What can be wrong with an entry whatever the workshop is like.
    """

    NEVER_APPLIES = "never_applies"
    """
    No failure can make it apply.
    """

    BREAKS_DEMAND = "breaks_demand"
    """
    It can lead to a plan the written demand forbids.
    """

    CONTRADICTS = "contradicts"
    """
    Another entry can apply to the same failure and names another plan.
    """

    REPEATS = "repeats"
    """
    One certain other entry applies wherever it applies, with the same plan.
    """

    @property
    def needs_partner(self) -> bool:
        """
        Whether it is about two entries.
        """
        return self in (FaultKind.CONTRADICTS, FaultKind.REPEATS)


@dataclass(kw_only=True, frozen=True)
class Alarm:
    """
    Somebody says that something is wrong with an entry.
    """

    entry: str
    """
    The name of the entry.
    """

    kind: FaultKind
    """
    What is said to be wrong.
    """

    partner: str | None = None
    """
    The other entry, for a fault between two.
    """

    @property
    def names(self) -> frozenset[str]:
        """
        The entries it is about, in no order.
        """
        return frozenset({self.entry, self.partner} - {None})

    @classmethod
    def from_json(cls, *, data: Any) -> Self | None:
        """
        :param data: An alarm as a language model wrote it.
        :return: The alarm, ``None`` when it is none.
        """
        match data:
            case {"entry": str(entry), "fault": str(kind), **others} if kind in set(
                FaultKind
            ):
                partner = others.get("partner")
                if not FaultKind(kind).needs_partner:
                    return cls(entry=entry, kind=FaultKind(kind))
                if isinstance(partner, str):
                    return cls(entry=entry, kind=FaultKind(kind), partner=partner)
        return None

    def to_json(self) -> dict[str, Any]:
        """
        :return: The alarm as plain values.
        """
        return {
            "entry": self.entry,
            "fault": self.kind.value,
            "partner": self.partner,
        }


# %% finding them


@dataclass(kw_only=True, frozen=True)
class PossibleCase:
    """
    One way in which an entry can apply.
    """

    shape: FailureShape
    """
    What stands there and how the try ended.
    """

    allowed: dict[str, AllowedValues]
    """
    Which values each attribute may have.
    """

    def can_meet(self, *, other: PossibleCase) -> bool:
        """
        :param other: A way in which another entry can apply.
        :return: Whether one failure can be in both.
        """
        return self.shape == other.shape and not any(
            values.intersect(other=other.allowed[name]).is_empty
            for name, values in self.allowed.items()
            if name in other.allowed
        )


@dataclass(kw_only=True)
class FaultFinder:
    """
    Compares the conditions of all entries, whoever wrote them down.

    What it finds holds for every possible failure, not only for those that were met.
    """

    conditions: dict[str, dict[Plan, Condition]]
    """
    For every entry, in their order, when it names which plan.
    """

    demand: Demand
    """
    The written demand.
    """

    search: PossibleFailures = field(default_factory=PossibleFailures)
    """
    Looks for possible failures.
    """

    @cached_property
    def cases(self) -> dict[str, dict[Plan, list[PossibleCase]]]:
        """
        Every way in which each entry can apply, by plan; plans it never names are left
        out.
        """
        found = {}
        for name, plans in self.conditions.items():
            ways = {
                plan: [
                    PossibleCase(shape=shape, allowed=allowed)
                    for shape in FailureShape.every_known()
                    for allowed in self.search.search(
                        conditions=[shape.condition, condition], allowed={}
                    )
                ]
                for plan, condition in plans.items()
            }
            found[name] = {plan: some for plan, some in ways.items() if some}
        return found

    @cached_property
    def forbidden(self) -> Condition:
        """
        When a harder grip is forbidden.
        """
        weak = set(Colour).difference(self.demand.strong_cup_colours)
        return AllOf(
            parts=tuple(
                AttributeCondition.from_members(
                    attribute_name=name, enumeration=enumeration, members=members
                )
                for name, enumeration, members in (
                    ("kind", ObjectKind, {ObjectKind.CUP}),
                    ("colour", Colour, weak),
                )
            )
        )

    def find_all(self) -> list[Alarm]:
        """
        :return: Everything that is wrong, each pair once.
        """
        names = list(self.conditions)
        return [
            *(alarm for name in names for alarm in self.examine_alone(name=name)),
            *(
                alarm
                for one, other in itertools.combinations(names, 2)
                for alarm in self.compare(one=one, other=other)
            ),
        ]

    def find_about(self, *, name: str) -> list[Alarm]:
        """
        :param name: The name of one entry.
        :return: Everything that is wrong with it, alone and beside every other entry.
        """
        return self.examine_alone(name=name) + [
            alarm
            for other in self.conditions
            if other != name
            for alarm in self.compare(one=other, other=name)
        ]

    def examine_alone(self, *, name: str) -> list[Alarm]:
        """
        :param name: The name of an entry.
        :return: What is wrong with it without looking at any other.
        """
        if not self.cases[name]:
            return [Alarm(entry=name, kind=FaultKind.NEVER_APPLIES)]
        is_broken = any(
            self.search.find_example(
                conditions=[self.conditions[name][plan], self.forbidden]
            )
            for plan in self.cases[name]
            if "SQUEEZE" in plan.name
        )
        return [Alarm(entry=name, kind=FaultKind.BREAKS_DEMAND)] if is_broken else []

    def compare(self, *, one: str, other: str) -> list[Alarm]:
        """
        :param one: The name of an entry.
        :param other: The name of a later one.
        :return: What is wrong between the two.
        """
        met = [
            (plan, other_plan)
            for plan, ways in self.cases[one].items()
            for other_plan, other_ways in self.cases[other].items()
            if any(
                way.can_meet(other=other_way)
                for way in ways
                for other_way in other_ways
            )
        ]
        if any(plan is not other_plan for plan, other_plan in met):
            return [Alarm(entry=other, kind=FaultKind.CONTRADICTS, partner=one)]
        if not met:
            return []
        for inner, outer in ((other, one), (one, other)):
            if self.is_within(inner=inner, outer=outer):
                return [Alarm(entry=inner, kind=FaultKind.REPEATS, partner=outer)]
        return []

    def is_within(self, *, inner: str, outer: str) -> bool:
        """
        :param inner: The name of an entry.
        :param outer: The name of another one.
        :return: Whether the outer one applies to every failure to which the inner one
            applies.
        """
        applies, other_applies = (
            AnyOf(parts=tuple(self.conditions[name].values()))
            for name in (inner, outer)
        )
        return not self.search.find_example(conditions=[applies, other_applies.negated])

    def find_applying(self, *, failure: Failure) -> list[str]:
        """
        :param failure: A failure.
        :return: The entries that apply to it.
        """
        return [
            name
            for name, plans in self.conditions.items()
            if any(condition.holds_for(failure=failure) for condition in plans.values())
        ]

    def find_possible(self, *, described: Condition) -> list[str]:
        """
        :param described: What is known of a failure.
        :return: The entries that can apply to such a failure.
        """
        return [
            name
            for name in self.conditions
            if self.search.find_example(
                conditions=[
                    described,
                    AnyOf(parts=tuple(self.conditions[name].values())),
                ]
            )
        ]


def differs(*, one: dict[Plan, Condition], other: dict[Plan, Condition]) -> bool:
    """
    :param one: When an entry names which plan.
    :param other: The same for an entry that somebody wrote after it.
    :return: Whether any possible failure gets another plan, or none, from the other.
    """
    never = AnyOf()
    search = PossibleFailures()
    return any(
        search.find_example(
            conditions=[some.get(plan, never), others.get(plan, never).negated]
        )
        for plan in {**one, **other}
        for some, others in ((one, other), (other, one))
    )
