"""
What is true of every kitchen, whatever a goal says: a kitchen that breaks one of these
laws does not count as possible.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

from conditions import (
    Amount,
    AmountCompares,
    Comparison,
    Condition,
    Every,
    Fact,
    FactHolds,
    Opposite,
    Relation,
    Some,
)
from situation import Situation

# %% writing laws


def number(*, fact: Fact, comparison: Comparison, value: float) -> Condition:
    """
    :param fact: A fact with a number.
    :param comparison: How it is compared.
    :param value: What with.
    :return: That it compares so.
    """
    return AmountCompares(
        amount=Amount(constant=-value, shares=((fact, 1.0),)), comparison=comparison
    )


def only_if(*, claim: Condition, needed: Condition) -> Condition:
    """
    :param claim: A condition.
    :param needed: What it cannot be without.
    :return: That the first comes with the second.
    """
    return Some(parts=(Opposite(condition=claim), needed))


# %% the laws


@dataclass(kw_only=True)
class KitchenLaws:
    """
    The laws of one kitchen, as far as they concern given facts.
    """

    start: Situation
    """
    The kitchen, for the names of its things, places and doors.
    """

    rounding: float = 0.003
    """
    How far recorded distances may be off, in metres.
    """

    widest_touching_gap: float = 0.1
    """
    The widest gap at which something may count as touching, in metres: the box around
    an open drawer is that much off.
    """

    def same_fact(self, *, fact: Fact) -> Fact:
        """
        :param fact: A fact.
        :return: The one spelling used for it: which of two things is named first does
            not matter.
        """
        things = {thing.name for thing in self.start.things}
        if (
            fact.relation is Relation.IS_INSIDE
            or not {fact.subject, fact.other} <= things
        ):
            return fact
        first, second = sorted((fact.subject, fact.other))
        return Fact(relation=fact.relation, subject=first, other=second)

    def respell(self, *, condition: Condition) -> Condition:
        """
        :param condition: A condition.
        :return: The same one, with every fact in its one spelling.
        """
        match condition:
            case FactHolds():
                return FactHolds(fact=self.same_fact(fact=condition.fact))
            case AmountCompares():
                amount = Amount(constant=condition.amount.constant)
                for fact, share in condition.amount.shares:
                    same = self.same_fact(fact=fact)
                    amount = amount.plus(other=Amount(shares=((same, share),)))
                return AmountCompares(amount=amount, comparison=condition.comparison)
            case Opposite():
                return Opposite(condition=self.respell(condition=condition.condition))
            case Every() | Some():
                return type(condition)(
                    parts=tuple(
                        self.respell(condition=part) for part in condition.parts
                    )
                )
        return condition

    def about(self, *, facts: set[Fact]) -> list[Condition]:
        """
        :param facts: What some goals ask, in the one spelling.
        :return: The laws that bind these facts.
        """
        laws: list[Condition] = []
        for fact in sorted(facts):
            laws += self._range_(fact=fact)
            if fact.relation is Relation.IS_TOUCHING:
                laws += self._touching_(fact=fact)
            if fact.relation is Relation.IS_INSIDE:
                laws += self._inside_(fact=fact, facts=facts)
            if fact.relation is Relation.OPENING and not fact.other:
                laws += self._widest_door_(fact=fact)
        return laws + self._detours_(facts=facts)

    def range_of(self, *, relation: Relation) -> tuple[float, float]:
        """
        :param relation: A relation with a number.
        :return: The lowest and the highest number it can have.
        """
        lowest = -0.02 if relation is Relation.HEIGHT else 0.0
        highest = {Relation.OPENING: 1.0, Relation.TILT: 180.0}
        return lowest, highest.get(relation, math.inf)

    def _range_(self, *, fact: Fact) -> list[Condition]:
        """
        :param fact: A fact.
        :return: That its number is in its range.
        """
        if fact.relation.is_true_or_false:
            return []
        lowest, highest = self.range_of(relation=fact.relation)
        laws = [number(fact=fact, comparison=Comparison.AT_LEAST, value=lowest)]
        if highest < math.inf:
            laws.append(number(fact=fact, comparison=Comparison.AT_MOST, value=highest))
        return laws

    def _touching_(self, *, fact: Fact) -> list[Condition]:
        """
        :param fact: That a thing touches something.
        :return: That there is no wide gap between them, and that what lies on the floor
            is not high up.
        """
        claim = FactHolds(fact=fact)
        if fact.other == "floor":
            height = Fact(relation=Relation.HEIGHT, subject=fact.subject)
            low = number(fact=height, comparison=Comparison.AT_MOST, value=0.02)
            return [only_if(claim=claim, needed=low)]
        if fact.other not in self.start.thing(fact.subject).gap_to:
            return []
        gap = Fact(relation=Relation.GAP, subject=fact.subject, other=fact.other)
        near = number(
            fact=gap, comparison=Comparison.AT_MOST, value=self.widest_touching_gap
        )
        return [only_if(claim=claim, needed=near)]

    def _inside_(self, *, fact: Fact, facts: set[Fact]) -> list[Condition]:
        """
        :param fact: That a thing is in a place or in a part of one.
        :param facts: What else is asked.
        :return: That being in a part is being in the whole, and that nothing is in two
            places at once.
        """
        laws = []
        for other in sorted(facts):
            if other.relation is not Relation.IS_INSIDE or other == fact:
                continue
            if other.subject != fact.subject:
                continue
            here, there = FactHolds(fact=fact), FactHolds(fact=other)
            if fact.other.startswith(f"{other.other}, "):
                laws.append(only_if(claim=here, needed=there))
            elif fact.other.split(", ")[0] != other.other.split(", ")[0]:
                laws.append(only_if(claim=here, needed=Opposite(condition=there)))
        return laws

    def _widest_door_(self, *, fact: Fact) -> list[Condition]:
        """
        :param fact: How far the widest open door of a place is open.
        :return: That this is the most any of its doors is open.
        """
        doors = [
            Fact(relation=Relation.OPENING, subject=fact.subject, other=door)
            for door in self.start.place(fact.subject).openings
        ]
        if not doors:
            return [number(fact=fact, comparison=Comparison.EQUAL, value=0.0)]
        differences = [Amount(shares=((fact, 1.0), (door, -1.0))) for door in doors]
        return [
            *(self._range_(fact=door)[1] for door in doors),
            *(self._range_(fact=door)[0] for door in doors),
            Every(
                parts=tuple(
                    AmountCompares(amount=amount, comparison=Comparison.AT_LEAST)
                    for amount in differences
                )
            ),
            Some(
                parts=tuple(
                    AmountCompares(amount=amount, comparison=Comparison.EQUAL)
                    for amount in differences
                )
            ),
        ]

    def _detours_(self, *, facts: set[Fact]) -> list[Condition]:
        """
        :param facts: What is asked.
        :return: That the way between two centres is never longer than the way over a third.
        """
        distances = {
            frozenset((fact.subject, fact.other)): fact
            for fact in facts
            if fact.relation is Relation.CENTRE_DISTANCE
        }
        things = sorted({name for pair in distances for name in pair})
        laws = []
        for three in itertools.combinations(things, 3):
            sides = [frozenset(pair) for pair in itertools.combinations(three, 2)]
            if any(side not in distances for side in sides):
                continue
            for longest in sides:
                detour = Amount(
                    constant=-self.rounding,
                    shares=tuple(
                        (distances[side], 1.0 if side == longest else -1.0)
                        for side in sides
                    ),
                )
                laws.append(
                    AmountCompares(amount=detour, comparison=Comparison.AT_MOST)
                )
        return laws
