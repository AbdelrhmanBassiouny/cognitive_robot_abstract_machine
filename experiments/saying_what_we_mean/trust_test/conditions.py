"""
The common form that goals from Python and from EQL are brought into, so that the same
questions can be put to both: facts about a kitchen, combined with and, or and not.
"""

from __future__ import annotations

import operator
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

import relations
from situation import Situation, Thing
from typing_extensions import Callable

# %% facts


class Relation(StrEnum):
    """
    What a goal can ask about a kitchen.
    """

    IS_TOUCHING = "is_touching"
    IS_INSIDE = "is_inside"
    GAP = "gap"
    CENTRE_DISTANCE = "centre_distance"
    OPENING = "opening"
    HEIGHT = "height"
    TILT = "tilt"
    MOVED = "moved"
    RADIUS = "radius"

    @property
    def is_true_or_false(self) -> bool:
        """
        :return: Whether it holds or not, rather than having a number.
        """
        return self in (Relation.IS_TOUCHING, Relation.IS_INSIDE)


@dataclass(kw_only=True, frozen=True, order=True)
class Fact:
    """
    One relation of certain objects, such as the gap between the plate and the bowl.
    """

    relation: Relation
    """
    What is asked.
    """

    subject: str
    """
    The name of the thing or place it is about.
    """

    other: str = ""
    """
    The name of the second object or of a door, empty where there is none.
    """

    def value_in(self, *, situation: Situation) -> float | bool:
        """
        :param situation: A kitchen.
        :return: What the relation gives there.
        """
        if self.relation is Relation.OPENING:
            place = situation.place(self.subject)
            return relations.opening(place=place, door=self.other)
        thing = situation.thing(self.subject)
        match self.relation:
            case Relation.IS_TOUCHING:
                return relations.is_touching(thing=thing, other=self.other)
            case Relation.IS_INSIDE:
                return relations.is_inside(thing=thing, place=self.other)
            case Relation.GAP:
                return relations.gap(thing=thing, other=self.other)
            case Relation.CENTRE_DISTANCE:
                return relations.centre_distance(thing=thing, other=self.other)
            case Relation.HEIGHT:
                return relations.height(thing=thing)
            case Relation.TILT:
                return relations.tilt(thing=thing)
            case Relation.MOVED:
                return relations.moved(thing=thing)
            case Relation.RADIUS:
                return relations.radius(thing=thing)


Answer = Callable[[Fact], float | bool]
"""
What gives the value of any fact, such as a kitchen or a table of values.
"""


# %% numbers


@dataclass(kw_only=True, frozen=True)
class Amount:
    """
    A sum of facts, each times a fixed number, and a fixed number.
    """

    constant: float = 0.0
    """
    The fixed number that is added.
    """

    shares: tuple[tuple[Fact, float], ...] = ()
    """
    Each fact with what it is multiplied by.
    """

    def scaled(self, *, factor: float) -> Amount:
        """
        :param factor: A number.
        :return: This amount times that number.
        """
        return Amount(
            constant=self.constant * factor,
            shares=tuple((fact, share * factor) for fact, share in self.shares),
        )

    def plus(self, *, other: Amount) -> Amount:
        """
        :param other: Another amount.
        :return: Their sum.
        """
        total = dict(self.shares)
        for fact, share in other.shares:
            total[fact] = total.get(fact, 0.0) + share
        return Amount(
            constant=self.constant + other.constant,
            shares=tuple((fact, share) for fact, share in total.items() if share),
        )

    def value_with(self, *, answer: Answer) -> float:
        """
        :param answer: Gives the value of any fact.
        :return: How much it is with these values.
        """
        return self.constant + sum(share * answer(fact) for fact, share in self.shares)


# %% conditions


class Condition(ABC):
    """
    Something that holds in a kitchen or does not.
    """

    @abstractmethod
    def holds_with(self, *, answer: Answer) -> bool:
        """
        :param answer: Gives the value of any fact.
        :return: Whether it holds with these values.
        """

    def holds_in(self, *, situation: Situation) -> bool:
        """
        :param situation: A kitchen.
        :return: Whether it holds there.
        """
        return self.holds_with(answer=lambda fact: fact.value_in(situation=situation))

    @abstractmethod
    def facts(self) -> set[Fact]:
        """
        :return: Every fact it depends on.
        """


@dataclass(kw_only=True, frozen=True)
class Known(Condition):
    """
    A condition that does not depend on the kitchen.
    """

    truth: bool
    """
    Whether it holds.
    """

    def holds_with(self, *, answer: Answer) -> bool:
        return self.truth

    def facts(self) -> set[Fact]:
        return set()


@dataclass(kw_only=True, frozen=True)
class FactHolds(Condition):
    """
    That a relation which is true or false is true.
    """

    fact: Fact
    """
    The relation and its objects.
    """

    def holds_with(self, *, answer: Answer) -> bool:
        return bool(answer(self.fact))

    def facts(self) -> set[Fact]:
        return {self.fact}


class Comparison(StrEnum):
    """
    How an amount is compared with zero.
    """

    BELOW = "<"
    AT_MOST = "<="
    ABOVE = ">"
    AT_LEAST = ">="
    EQUAL = "="

    def compares(self, *, amount: float) -> bool:
        """
        :param amount: A number.
        :return: Whether it compares with zero in this way.
        """
        python_operator = {
            Comparison.BELOW: operator.lt,
            Comparison.AT_MOST: operator.le,
            Comparison.ABOVE: operator.gt,
            Comparison.AT_LEAST: operator.ge,
            Comparison.EQUAL: operator.eq,
        }
        return python_operator[self](amount, 0.0)


@dataclass(kw_only=True, frozen=True)
class AmountCompares(Condition):
    """
    That an amount is below, above or equal to zero.
    """

    amount: Amount
    """
    The amount: the left side of a comparison minus the right side.
    """

    comparison: Comparison
    """
    How it compares with zero.
    """

    def holds_with(self, *, answer: Answer) -> bool:
        return self.comparison.compares(amount=self.amount.value_with(answer=answer))

    def facts(self) -> set[Fact]:
        return {fact for fact, _ in self.amount.shares}


@dataclass(kw_only=True, frozen=True)
class Opposite(Condition):
    """
    That another condition does not hold.
    """

    condition: Condition
    """
    The other condition.
    """

    def holds_with(self, *, answer: Answer) -> bool:
        return not self.condition.holds_with(answer=answer)

    def facts(self) -> set[Fact]:
        return self.condition.facts()


@dataclass(kw_only=True, frozen=True)
class Combination(Condition, ABC):
    """
    Several conditions taken together.
    """

    parts: tuple[Condition, ...]
    """
    The conditions.
    """

    def facts(self) -> set[Fact]:
        return {fact for part in self.parts for fact in part.facts()}


@dataclass(kw_only=True, frozen=True)
class Every(Combination):
    """
    That all of several conditions hold.
    """

    def holds_with(self, *, answer: Answer) -> bool:
        return all(part.holds_with(answer=answer) for part in self.parts)


@dataclass(kw_only=True, frozen=True)
class Some(Combination):
    """
    That at least one of several conditions holds.
    """

    def holds_with(self, *, answer: Answer) -> bool:
        return any(part.holds_with(answer=answer) for part in self.parts)


# %% asking a kitchen about its size


def radius_of(*, thing: Thing | str, start: Situation) -> Amount:
    """
    :param thing: A thing or its name.
    :param start: The kitchen it stands in.
    :return: Its radius as a fixed number, since things do not change their size.
    """
    return Amount(constant=start.thing(relations.name_of(thing)).radius)
