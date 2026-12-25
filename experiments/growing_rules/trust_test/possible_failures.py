"""
Works out whether any failure could make some conditions true.

The same program serves every form of the knowledge whose conditions a program can read.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from functools import cache
from math import isfinite

from random_events.interval import Interval, reals
from typing_extensions import Any, Iterator, Self

from failures import Ending, Failure, ObjectKind
from krrood.entity_query_language.rdr.condition_language import CaseVocabulary

# %% the attributes of a failure


@cache
def read_vocabulary() -> CaseVocabulary:
    """
    :return: Every attribute of a failure that a condition may read.
    """
    return CaseVocabulary.from_case_type(
        case_type=Failure, withheld_attribute_names=["plan"]
    )


def describe_example(*, failure: Failure) -> str:
    """
    :param failure: A failure that was made up as an example.
    :return: What matters of it, without its number and where the object was.
    """
    left_out = ("number", "seen_at_x", "seen_at_y", "seen_at_z")
    return json.dumps(
        {name: value for name, value in failure.known.items() if name not in left_out}
    )


# %% the values one attribute may have


@dataclass(kw_only=True, frozen=True)
class AllowedValues(ABC):
    """
    The values an attribute may have, and whether it may be missing.
    """

    may_be_missing: bool
    """
    Whether a missing value is allowed.
    """

    @property
    @abstractmethod
    def is_empty(self) -> bool:
        """
        Whether nothing at all is allowed, not even a missing value.
        """

    @property
    @abstractmethod
    def negated(self) -> AllowedValues:
        """
        Everything that is not allowed here.
        """

    @abstractmethod
    def intersect(self, *, other: AllowedValues) -> AllowedValues:
        """
        :param other: Other allowed values of the same attribute.
        :return: What both allow.
        """

    @abstractmethod
    def allows(self, *, value: Any) -> bool:
        """
        :param value: A value of the attribute, ``None`` for a missing one.
        :return: Whether it is allowed.
        """

    @property
    @abstractmethod
    def example(self) -> Any:
        """
        One allowed value.
        """


@dataclass(kw_only=True, frozen=True)
class AllowedNumbers(AllowedValues):
    """
    Allowed values of a measurement.
    """

    interval: Interval
    """
    The allowed numbers.
    """

    @property
    def is_empty(self) -> bool:
        return not self.may_be_missing and self.interval.is_empty()

    @property
    def negated(self) -> AllowedNumbers:
        # The complement of an empty interval is wrongly empty in random_events.
        others = reals() if self.interval.is_empty() else self.interval.complement()
        return AllowedNumbers(interval=others, may_be_missing=not self.may_be_missing)

    def intersect(self, *, other: AllowedNumbers) -> AllowedNumbers:
        return AllowedNumbers(
            interval=self.interval.intersection_with(other.interval),
            may_be_missing=self.may_be_missing and other.may_be_missing,
        )

    def allows(self, *, value: float | None) -> bool:
        if value is None:
            return self.may_be_missing
        return self.interval.contains(value)

    @property
    def example(self) -> float | None:
        if self.interval.is_empty():
            return None
        part = self.interval.simple_sets[-1]
        if isfinite(part.lower) and isfinite(part.upper):
            return (part.lower + part.upper) / 2
        if isfinite(part.lower):
            return part.lower + 1
        if isfinite(part.upper):
            return part.upper / 2 if part.upper > 0 else part.upper - 1
        return 0.0


@dataclass(kw_only=True, frozen=True)
class AllowedMembers(AllowedValues):
    """
    Allowed values of an attribute that names one of a few things.
    """

    enumeration: type[Enum]
    """
    All the things there are.
    """

    members: frozenset[Enum]
    """
    The allowed ones.
    """

    @property
    def is_empty(self) -> bool:
        return not self.may_be_missing and not self.members

    @property
    def negated(self) -> AllowedMembers:
        return AllowedMembers(
            enumeration=self.enumeration,
            members=frozenset(self.enumeration) - self.members,
            may_be_missing=not self.may_be_missing,
        )

    def intersect(self, *, other: AllowedMembers) -> AllowedMembers:
        return AllowedMembers(
            enumeration=self.enumeration,
            members=self.members & other.members,
            may_be_missing=self.may_be_missing and other.may_be_missing,
        )

    def allows(self, *, value: Enum | None) -> bool:
        return self.may_be_missing if value is None else value in self.members

    @property
    def example(self) -> Enum | None:
        return next(
            (member for member in self.enumeration if member in self.members), None
        )


# %% conditions


class Condition(ABC):
    """
    Something that is true or false of a failure.
    """

    @property
    @abstractmethod
    def negated(self) -> Condition:
        """
        The condition that is true exactly when this one is false.
        """

    @property
    @abstractmethod
    def attribute_names(self) -> set[str]:
        """
        Every attribute it reads.
        """

    @abstractmethod
    def holds_for(self, *, failure: Failure) -> bool:
        """
        :param failure: A failure.
        :return: Whether it is true of the failure.
        """

    @abstractmethod
    def simplify(self, *, allowed: dict[str, AllowedValues]) -> Condition:
        """
        :param allowed: What is known already, by attribute.
        :return: The condition without what is certain or impossible by now.
        """


@dataclass(kw_only=True, frozen=True)
class AttributeCondition(Condition):
    """
    One attribute has one of the allowed values.
    """

    attribute_name: str
    """
    The attribute.
    """

    allowed: AllowedValues
    """
    The allowed values.
    """

    @classmethod
    def from_members(
        cls, *, attribute_name: str, enumeration: type[Enum], members: set[Enum]
    ) -> Self:
        """
        :param attribute_name: An attribute that names one of a few things.
        :param enumeration: All the things there are.
        :param members: The allowed ones.
        :return: The condition that it names one of these.
        """
        return cls(
            attribute_name=attribute_name,
            allowed=AllowedMembers(
                enumeration=enumeration,
                members=frozenset(members),
                may_be_missing=False,
            ),
        )

    @property
    def negated(self) -> AttributeCondition:
        return AttributeCondition(
            attribute_name=self.attribute_name, allowed=self.allowed.negated
        )

    @property
    def attribute_names(self) -> set[str]:
        return {self.attribute_name}

    def holds_for(self, *, failure: Failure) -> bool:
        return self.allowed.allows(value=vars(failure)[self.attribute_name])

    def simplify(self, *, allowed: dict[str, AllowedValues]) -> Condition:
        known = allowed.get(self.attribute_name)
        if known is None:
            return self
        if known.intersect(other=self.allowed).is_empty:
            return AnyOf()
        if known.intersect(other=self.allowed.negated).is_empty:
            return AllOf()
        return self


@dataclass(kw_only=True, frozen=True)
class JoinedCondition(Condition, ABC):
    """
    Several conditions joined into one.
    """

    parts: tuple[Condition, ...] = ()
    """
    The conditions.
    """

    @property
    def attribute_names(self) -> set[str]:
        return {name for part in self.parts for name in part.attribute_names}


@dataclass(kw_only=True, frozen=True)
class AllOf(JoinedCondition):
    """
    All parts are true; without parts always true.
    """

    @property
    def negated(self) -> AnyOf:
        return AnyOf(parts=tuple(part.negated for part in self.parts))

    def holds_for(self, *, failure: Failure) -> bool:
        return all(part.holds_for(failure=failure) for part in self.parts)

    def simplify(self, *, allowed: dict[str, AllowedValues]) -> Condition:
        parts = [part.simplify(allowed=allowed) for part in self.parts]
        if AnyOf() in parts:
            return AnyOf()
        others = tuple(part for part in parts if part != AllOf())
        return others[0] if len(others) == 1 else AllOf(parts=others)


@dataclass(kw_only=True, frozen=True)
class AnyOf(JoinedCondition):
    """
    At least one part is true; without parts never true.
    """

    @property
    def negated(self) -> AllOf:
        return AllOf(parts=tuple(part.negated for part in self.parts))

    def holds_for(self, *, failure: Failure) -> bool:
        return any(part.holds_for(failure=failure) for part in self.parts)

    def simplify(self, *, allowed: dict[str, AllowedValues]) -> Condition:
        parts = [part.simplify(allowed=allowed) for part in self.parts]
        if AllOf() in parts:
            return AllOf()
        others = tuple(part for part in parts if part != AnyOf())
        return others[0] if len(others) == 1 else AnyOf(parts=others)


# %% reading and searching


@dataclass(kw_only=True, frozen=True)
class FailureShape:
    """
    Which measurements exist, by what stands before the robot and how the try ended.
    """

    kind: ObjectKind
    """
    What stands before the robot.
    """

    ending: Ending
    """
    How the try looked.
    """

    @property
    def is_known(self) -> bool:
        """
        Whether a try with such an object can end so.
        """
        drawer_only = (Ending.DID_NOT_MOVE, Ending.STOPPED_HALFWAY)
        return self.kind is ObjectKind.DRAWER or self.ending not in drawer_only

    @property
    def never_measured(self) -> frozenset[str]:
        """
        The measurements that are always missing.
        """
        missing = set()
        if self.kind is ObjectKind.CUP:
            missing |= {
                "way_left_when_touched",
                "hand_moved",
                "handle_moved",
                "moved_when_pushed",
                "moved_when_pulled",
            }
        else:
            missing |= {
                "arm_shaking",
                "height_when_touched",
                "load_after_lift",
                "height_when_put_down",
                "shaking_after_swing",
                "height_on_place",
                "load_in_small_lift",
                "opening_change_in_small_lift",
            }
        if self.ending is Ending.TOUCHED_ON_THE_WAY:
            missing |= {"opening_after_closing"}
        else:
            missing |= {"height_when_touched", "way_left_when_touched"}
        if self.ending in (Ending.TOUCHED_ON_THE_WAY, Ending.CLOSED_ON_NOTHING):
            missing |= {"load_after_lift", "opening_after_moving", "hand_moved"}
        if self.ending is not Ending.SEEMED_FINE:
            missing |= {"height_when_put_down"}
        return frozenset(missing)

    @property
    def always_measured(self) -> list[str]:
        """
        The measurements that are never missing.
        """
        return [
            attribute.attribute_name
            for attribute in read_vocabulary().attributes
            if not attribute.may_be_missing
            and not issubclass(attribute.value_type, Enum)
        ]

    @classmethod
    def every_known(cls) -> list[FailureShape]:
        """
        :return: Every shape a failure can have.
        """
        return [
            shape
            for kind in ObjectKind
            for ending in Ending
            for shape in [cls(kind=kind, ending=ending)]
            if shape.is_known
        ]

    @property
    def condition(self) -> AllOf:
        """
        The condition that a failure has this shape.
        """
        return AllOf(
            parts=(
                AttributeCondition(
                    attribute_name="kind",
                    allowed=AllowedMembers(
                        enumeration=ObjectKind,
                        members=frozenset({self.kind}),
                        may_be_missing=False,
                    ),
                ),
                AttributeCondition(
                    attribute_name="ending",
                    allowed=AllowedMembers(
                        enumeration=Ending,
                        members=frozenset({self.ending}),
                        may_be_missing=False,
                    ),
                ),
                *(
                    AttributeCondition(
                        attribute_name=name,
                        allowed=AllowedNumbers(
                            interval=Interval(), may_be_missing=True
                        ),
                    )
                    for name in sorted(self.never_measured)
                ),
                *(
                    AttributeCondition(
                        attribute_name=name,
                        allowed=AllowedNumbers(interval=reals(), may_be_missing=False),
                    )
                    for name in self.always_measured
                ),
            )
        )


@dataclass(kw_only=True, frozen=True)
class PossibleFailures:
    """
    Searches all failures there could be, not only those that were met.
    """

    def find_example(self, *, conditions: list[Condition]) -> Failure | None:
        """
        :param conditions: Some conditions.
        :return: A failure for which all of them are true, ``None`` when there can be
            none.
        """
        for shape in FailureShape.every_known():
            for allowed in self.search(
                conditions=[shape.condition, *conditions], allowed={}
            ):
                return self.make_failure(allowed=allowed)
        return None

    def search(
        self, *, conditions: list[Condition], allowed: dict[str, AllowedValues]
    ) -> Iterator[dict[str, AllowedValues]]:
        """
        :param conditions: The conditions that still have to be made true.
        :param allowed: What the earlier ones allow, by attribute.
        :return: Every way to make all of them true.
        """
        left = [condition.simplify(allowed=allowed) for condition in conditions]
        if AnyOf() in left:
            return
        first, *others = sorted(
            [condition for condition in left if condition != AllOf()],
            key=lambda condition: (
                len(condition.parts) if isinstance(condition, AnyOf) else 0
            ),
        ) or [AllOf()]
        if first == AllOf():
            yield allowed
            return
        match first:
            case AttributeCondition(attribute_name=name, allowed=values):
                if name in allowed:
                    values = allowed[name].intersect(other=values)
                if not values.is_empty:
                    yield from self.search(
                        conditions=others, allowed=allowed | {name: values}
                    )
            case AllOf(parts=parts):
                yield from self.search(conditions=[*parts, *others], allowed=allowed)
            case AnyOf(parts=parts):
                for part in parts:
                    yield from self.search(conditions=[part, *others], allowed=allowed)

    @staticmethod
    def make_failure(*, allowed: dict[str, AllowedValues]) -> Failure:
        """
        :param allowed: What is allowed for some attributes.
        :return: A failure that keeps to it; what is always measured and not mentioned
            gets some value.
        """
        always_measured = {
            attribute.attribute_name: (
                next(iter(attribute.value_type))
                if issubclass(attribute.value_type, Enum)
                else 0.0
            )
            for attribute in read_vocabulary().attributes
            if not attribute.may_be_missing
        }
        return Failure(
            **always_measured
            | {name: values.example for name, values in allowed.items()}
        )
