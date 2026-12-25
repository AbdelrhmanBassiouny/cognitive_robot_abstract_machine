"""
Goals about a kitchen, with their plain-Python relations spelled out as fields of one
record, so that every part of EQL can look into them.
"""

from __future__ import annotations

import operator
import sys
from dataclasses import dataclass, make_dataclass
from functools import cached_property, reduce
from types import ModuleType

from typing_extensions import Any

from conditions import (
    Amount,
    AmountCompares,
    Comparison,
    Condition,
    Every,
    Fact,
    FactHolds,
    Known,
    Opposite,
    Some,
)
from krrood.entity_query_language.factories import and_, not_, or_
from krrood.symbol_graph.symbol_graph import Symbol
from situation import Situation

# %% the record


@dataclass(kw_only=True)
class CannotBeSpelledOut(Exception):
    """
    A goal has a part that says nothing about a record.
    """

    reason: str
    """
    What it is.
    """

    def __str__(self) -> str:
        return self.reason


@dataclass(kw_only=True)
class RecordOfFacts:
    """
    A class with one field for each fact that some goals ask about.
    """

    name: str
    """
    The name of the class.
    """

    facts: list[Fact]
    """
    The facts.
    """

    @cached_property
    def fields(self) -> dict[Fact, str]:
        """
        :return: The name of the field for each fact.
        """
        return {fact: f"fact_{number}" for number, fact in enumerate(self.facts)}

    @cached_property
    def record_type(self) -> type:
        """
        :return: The class, which a module of its own holds so that it can be imported.
        """
        made = make_dataclass(
            self.name,
            [("kitchen", int)]
            + [
                (self.fields[fact], bool if fact.relation.is_true_or_false else float)
                for fact in self.facts
            ],
            bases=(Symbol,),
            kw_only=True,
            eq=False,
        )
        module = ModuleType(f"records_of_{self.name.lower()}")
        made.__module__ = module.__name__
        setattr(module, self.name, made)
        sys.modules[module.__name__] = module
        return made

    def record(self, *, kitchen: int, situation: Situation) -> Any:
        """
        :param kitchen: The number of a kitchen.
        :param situation: What is known about it.
        :return: Its record.
        """
        return self.record_type(
            kitchen=kitchen,
            **{
                self.fields[fact]: (bool if fact.relation.is_true_or_false else float)(
                    fact.value_in(situation=situation)
                )
                for fact in self.facts
            },
        )


# %% a condition over the record


@dataclass(kw_only=True)
class SpellingOut:
    """
    Writes a goal in its common form as an EQL condition about one record.
    """

    records: RecordOfFacts
    """
    The class of the record.
    """

    record: Any
    """
    The variable for the record.
    """

    @cached_property
    def values(self) -> dict[Fact, Any]:
        """
        :return: The attribute of the record for each fact.
        """
        return {
            fact: operator.attrgetter(name)(self.record)
            for fact, name in self.records.fields.items()
        }

    def condition_of(self, *, goal: Condition) -> Any:
        """
        :param goal: A goal in the common form.
        :return: It in EQL.
        """
        match goal:
            case Known():
                raise CannotBeSpelledOut(reason="a part that is always the same")
            case FactHolds():
                return self.values[goal.fact] == True  # noqa: E712
            case Opposite():
                return not_(self.condition_of(goal=goal.condition))
            case Every() | Some():
                parts = [self.condition_of(goal=part) for part in goal.parts]
                if len(parts) == 1:
                    return parts[0]
                return (and_ if isinstance(goal, Every) else or_)(*parts)
            case AmountCompares():
                return self._comparison_(goal=goal)
        raise CannotBeSpelledOut(reason=type(goal).__name__)

    def _comparison_(self, *, goal: AmountCompares) -> Any:
        """
        :param goal: A comparison of a sum with zero.
        :return: It in EQL, without a sum where one fact is enough.
        """
        shares = goal.amount.shares
        if not shares:
            raise CannotBeSpelledOut(reason="a part that is always the same")
        first, share = shares[0]
        left = self.values[first]
        limit = -goal.amount.constant / share
        rest = Amount(
            shares=tuple((fact, -other / share) for fact, other in shares[1:])
        )
        right: Any = limit
        if rest.shares:
            right = reduce(
                lambda total, pair: total + self.values[pair[0]] * pair[1],
                rest.shares[1:],
                self.values[rest.shares[0][0]] * rest.shares[0][1] + limit,
            )
        comparison = goal.comparison if share > 0 else _turned(goal.comparison)
        match comparison:
            case Comparison.BELOW:
                return left < right
            case Comparison.AT_MOST:
                return left <= right
            case Comparison.ABOVE:
                return left > right
            case Comparison.AT_LEAST:
                return left >= right
        return left == right


def _turned(comparison: Comparison) -> Comparison:
    """
    :param comparison: A comparison.
    :return: The one that holds after both sides were multiplied by a number below zero.
    """
    return {
        Comparison.BELOW: Comparison.ABOVE,
        Comparison.AT_MOST: Comparison.AT_LEAST,
        Comparison.ABOVE: Comparison.BELOW,
        Comparison.AT_LEAST: Comparison.AT_MOST,
        Comparison.EQUAL: Comparison.EQUAL,
    }[comparison]


def without_known_parts(*, goal: Condition) -> Condition:
    """
    :param goal: A goal in the common form.
    :return: The same goal without parts that are always true or always false.
    """
    match goal:
        case Opposite():
            inner = without_known_parts(goal=goal.condition)
            if isinstance(inner, Known):
                return Known(truth=not inner.truth)
            return Opposite(condition=inner)
        case AmountCompares() if not goal.amount.shares:
            return Known(truth=goal.comparison.compares(amount=goal.amount.constant))
        case Every() | Some():
            decisive = isinstance(goal, Some)
            parts = [without_known_parts(goal=part) for part in goal.parts]
            if any(isinstance(one, Known) and one.truth is decisive for one in parts):
                return Known(truth=decisive)
            open_parts = tuple(one for one in parts if not isinstance(one, Known))
            if not open_parts:
                return Known(truth=not decisive)
            return (
                open_parts[0] if len(open_parts) == 1 else type(goal)(parts=open_parts)
            )
    return goal
