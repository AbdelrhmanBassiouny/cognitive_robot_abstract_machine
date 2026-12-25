"""
Rule trees with many rules: they are evaluated at all, and an evaluation takes a number
of steps that grows no faster than the number of rules.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from types import FrameType

import pytest
from typing_extensions import Any, Self

from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.factories import (
    add,
    alternative,
    deduced_variable,
    in_,
    next_rule,
    not_,
    refinement,
    set_of,
    variable,
)
from krrood.entity_query_language.query.query import SetOf

# %% rule trees and the steps they take


@dataclass(kw_only=True)
class NumberedRules:
    """
    A rule tree with one rule for each number from zero on, which labels that number.
    """

    number: Variable
    """
    The variable the rules label.
    """

    label: Variable
    """
    The variable the rules conclude.
    """

    query: SetOf
    """
    The query that holds the rules.
    """

    @classmethod
    def from_rule_type(
        cls, *, add_rule: Callable[..., Any], number_of_rules: int, numbers: list[int]
    ) -> Self:
        """
        :param add_rule: Adds each rule after the first one to the rule tree.
        :param number_of_rules: How many rules to write.
        :param numbers: The numbers to label.
        :return: The rule tree, whose first rule holds for every number if the others
            are to refine it.
        """
        number = variable(int, domain=numbers)
        label = deduced_variable(str)
        numbers_of_first_rule = numbers if add_rule is refinement else [0]
        query = set_of(number, label).where(in_(number, numbers_of_first_rule))
        with query:
            add(label, cls.expected_label(number=0))
        for rule_number in range(1, number_of_rules):
            with query:
                with add_rule(number == rule_number):
                    add(label, cls.expected_label(number=rule_number))
        return cls(number=number, label=label, query=query)

    @staticmethod
    def expected_label(*, number: int) -> str:
        """
        :param number: A number that one of the rules is for.
        :return: The label it gets.
        """
        return f"label of {number}"

    def read_labels(self) -> list[tuple[int, str]]:
        """
        :return: Each number that got a label, with that label.
        """
        return [
            (answer[self.number], answer[self.label])
            for answer in self.query.evaluate()
        ]


@dataclass(kw_only=True)
class StepCounter:
    """
    Counts the calls of Python functions, each generator that goes on included, while it
    is entered.
    """

    number_of_steps: int = field(init=False, default=0)
    """
    How many calls were counted.
    """

    _previous_profiler: Callable[[FrameType, str, Any], object] | None = field(
        init=False, default=None
    )
    """
    What was called for each step before this counter was entered.
    """

    def __enter__(self) -> Self:
        self._previous_profiler = sys.getprofile()
        sys.setprofile(self._count)
        return self

    def __exit__(self, *_: object) -> None:
        sys.setprofile(self._previous_profiler)

    def _count(self, frame: FrameType, event: str, argument: object) -> None:
        """
        Count a call; the parameters are those of :func:`sys.setprofile`.
        """
        self.number_of_steps += event == "call"


def number_of_steps_to_read(
    *, add_rule: Callable[..., Any], number_of_rules: int
) -> int:
    """
    :param add_rule: Adds each rule after the first one to the rule tree.
    :param number_of_rules: How many rules the rule tree has.
    :return: The steps that labelling one number takes with these rules, once they were
        read before.
    """
    last_number = number_of_rules - 1
    rules = NumberedRules.from_rule_type(
        add_rule=add_rule, number_of_rules=number_of_rules, numbers=[last_number]
    )
    expected_labels = [(last_number, rules.expected_label(number=last_number))]
    assert rules.read_labels() == expected_labels
    with StepCounter() as steps:
        assert rules.read_labels() == expected_labels
    return steps.number_of_steps


# %% growth


@pytest.mark.parametrize("add_rule", [alternative, refinement, next_rule])
def test_steps_grow_no_faster_than_the_number_of_rules(add_rule: Callable[..., Any]):
    """
    Twice as many rules take at most twice as many steps.
    """
    steps_of_100, steps_of_200 = (
        number_of_steps_to_read(add_rule=add_rule, number_of_rules=number_of_rules)
        for number_of_rules in (100, 200)
    )

    assert steps_of_200 <= 2 * steps_of_100


# %% many rules


@pytest.mark.parametrize("add_rule", [alternative, refinement, next_rule])
def test_a_thousand_rules_label_the_numbers_they_are_for(add_rule: Callable[..., Any]):
    """
    The first rule, one in the middle and the last one of a long list all conclude.
    """
    numbers = [0, 500, 999]
    rules = NumberedRules.from_rule_type(
        add_rule=add_rule, number_of_rules=1000, numbers=numbers
    )

    assert sorted(rules.read_labels()) == [
        (number, rules.expected_label(number=number)) for number in numbers
    ]


def test_a_thousand_mixed_rules_conclude_as_in_a_short_list():
    """
    Refinements and alternatives in turn, and then rules that conclude in addition,
    label the numbers as each of them is meant to.
    """
    number = variable(int, domain=[600, 601, 602, 603])
    label = deduced_variable(str)
    query = set_of(number, label).where(in_(number, [600, 602]))
    with query:
        add(label, "first")
        for rule_number in range(2, 602):
            add_rule = alternative if rule_number % 2 else refinement
            with add_rule(number == rule_number):
                add(label, f"{add_rule.__name__} {rule_number}")
        for rule_number in range(602, 1001):
            with next_rule(number == rule_number):
                add(label, f"next {rule_number}")

    assert sorted((answer[number], answer[label]) for answer in query.evaluate()) == [
        (600, "refinement 600"),
        (601, "alternative 601"),
        (602, "first"),
        (602, "next 602"),
        (603, "next 603"),
    ]


# %% deep expressions


def test_expression_deeper_than_the_recursion_limit_is_walked_from_its_root_down():
    """
    A root knows every expression below it, and gives them from the top to the bottom.
    """
    is_positive = variable(int, domain=[1]) > 0
    expressions = [is_positive]
    for _ in range(2 * sys.getrecursionlimit()):
        expressions.append(not_(expressions[-1]))
    root = expressions[-1]

    descendant_ids = [descendant._id_ for descendant in root._descendants_]

    assert descendant_ids[: len(expressions) - 1] == [
        expression._id_ for expression in expressions[-2::-1]
    ]
    assert set(descendant_ids) <= root._expression_id_cache_.keys()
