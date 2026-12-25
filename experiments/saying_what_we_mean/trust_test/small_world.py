"""
A small world: every possible kitchen that differs in what some goals ask about, each
number once at every limit and once between any two.

Small enough to be tried out.
"""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property

from conditions import (
    AmountCompares,
    Combination,
    Comparison,
    Condition,
    Fact,
    Opposite,
)
from edited_kitchen import EditedKitchen
from laws import KitchenLaws
from situation import Situation

# %% comparisons


def comparisons_in(*, condition: Condition) -> Iterator[AmountCompares]:
    """
    :param condition: A condition.
    :return: Every comparison in it.
    """
    match condition:
        case AmountCompares():
            yield condition
        case Opposite():
            yield from comparisons_in(condition=condition.condition)
        case Combination():
            for part in condition.parts:
                yield from comparisons_in(condition=part)


# %% the world


@dataclass(kw_only=True)
class SmallWorld:
    """
    The possible kitchens that matter to some conditions.
    """

    conditions: list[Condition]
    """
    What is asked about the kitchens.
    """

    laws: KitchenLaws
    """
    What makes a kitchen possible.
    """

    kitchen: Situation
    """
    Where everything that is not asked about is taken from.
    """

    @cached_property
    def facts(self) -> list[Fact]:
        """
        :return: What is asked, each fact in its one spelling.
        """
        asked = {fact for condition in self.conditions for fact in condition.facts()}
        return sorted({self.laws.same_fact(fact=fact) for fact in asked})

    @cached_property
    def binding_laws(self) -> list[Condition]:
        """
        :return: The laws that concern only what is asked.
        """
        asked = set(self.facts)
        return [law for law in self.laws.about(facts=asked) if law.facts() <= asked]

    @cached_property
    def is_complete(self) -> bool:
        """
        :return: Whether trying out the values settles the question: each comparison must be
            about a single measured number.
        """
        return all(
            len(comparison.amount.shares) <= 1
            for condition in (*self.conditions, *self.binding_laws)
            for comparison in comparisons_in(condition=condition)
        )

    def limits_in(self, *, conditions: list[Condition]) -> dict[Fact, set[float]]:
        """
        :param conditions: Goals or laws.
        :return: The numbers they compare each fact with.
        """
        limits: dict[Fact, set[float]] = {fact: set() for fact in self.facts}
        for condition in conditions:
            for comparison in comparisons_in(condition=condition):
                for fact, share in comparison.amount.shares:
                    limits[self.laws.same_fact(fact=fact)].add(
                        round(-comparison.amount.constant / share, 9)
                    )
        return limits

    @cached_property
    def limits(self) -> dict[Fact, set[float]]:
        """
        :return: The numbers the goals compare each fact with.
        """
        return self.limits_in(conditions=self.conditions)

    @cached_property
    def values(self) -> dict[Fact, list[float | bool]]:
        """
        :return: The values each fact is tried with.
        """
        return {
            fact: [True, False]
            if fact.relation.is_true_or_false
            else self._values_between_(fact=fact)
            for fact in self.facts
        }

    def _values_between_(self, *, fact: Fact) -> list[float]:
        """
        :param fact: A fact with a number.
        :return: Every limit it can reach, and one value in each gap between them.
        """
        edges = self._edges_of_(fact=fact)
        middles = {
            round((low + high) / 2, 4) for low, high in itertools.pairwise(edges)
        }
        demanded = self.limits_in(
            conditions=[
                comparison
                for law in self.binding_laws
                for comparison in comparisons_in(condition=law)
                if comparison.comparison is Comparison.EQUAL
            ]
        )
        exact = {
            limit
            for limit in self.limits[fact] | demanded[fact]
            if edges[0] <= limit <= edges[-1]
        }
        return sorted({*middles, *edges[1:-1], *exact})

    def _edges_of_(self, *, fact: Fact) -> list[float]:
        """
        :param fact: A fact with a number.
        :return: The lowest number it can have, every limit in between and a highest one.
        """
        lowest, highest = self.laws.range_of(relation=fact.relation)
        lawful = self.limits_in(conditions=self.binding_laws)[fact]
        between = sorted(
            limit for limit in self.limits[fact] | lawful if lowest < limit < highest
        )
        if highest == math.inf:
            highest = max([lowest, *between]) * 1.5 + 0.1
        return [lowest, *between, highest]

    def varied(
        self, *, values: dict[Fact, float | bool], chance: random.Random
    ) -> dict[Fact, float | bool]:
        """
        :param values: Values of the facts, none of them at a limit.
        :param chance: Draws the new numbers.
        :return: The same kitchen to every goal: each number stays between the same limits.
        """
        varied = dict(values)
        for fact, value in values.items():
            if fact.relation.is_true_or_false:
                continue
            for low, high in itertools.pairwise(self._edges_of_(fact=fact)):
                if low < value < high:
                    share = chance.uniform(0.15, 0.85)
                    varied[fact] = round(low + share * (high - low), 3)
        return varied

    @property
    def size(self) -> int:
        """
        :return: How many combinations of values there are.
        """
        return math.prod(len(values) for values in self.values.values())

    def possible_values(
        self, *, fixed: dict[Fact, float | bool] | None = None
    ) -> Iterator[dict[Fact, float | bool]]:
        """
        :param fixed: Values that are not to be varied.
        :return: Every combination of values that breaks no law.
        """
        choices = {
            fact: [fixed[fact]] if fixed and fact in fixed else values
            for fact, values in self.values.items()
        }
        for combination in itertools.product(*choices.values()):
            values = dict(zip(choices, combination))
            if all(
                law.holds_with(answer=values.__getitem__) for law in self.binding_laws
            ):
                yield values

    def is_at_a_limit(self, *, values: dict[Fact, float | bool]) -> bool:
        """
        :param values: Values of the facts.
        :return: Whether one of them is exactly a number it is compared with.
        """
        return any(
            not fact.relation.is_true_or_false and value in self.limits[fact]
            for fact, value in values.items()
        )

    def kitchen_with(self, *, values: dict[Fact, float | bool]) -> Situation:
        """
        :param values: Values of the facts.
        :return: The kitchen in which they are so.
        """
        edited = EditedKitchen.copy_of(situation=self.kitchen)
        edited.set_all(values=values)
        return edited.situation
