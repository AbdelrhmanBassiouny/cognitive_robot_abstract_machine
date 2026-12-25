"""
Tests that every next rule starts a chain of its own, whose alternatives conclude only
where no earlier rule of the same chain does.
"""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass, field

import pytest

from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.factories import (
    add,
    alternative,
    deduced_variable,
    in_,
    next_rule,
    refinement,
    set_of,
    variable,
)
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.entity_query_language.query.query import Query

# %% rules to be written


@dataclass(kw_only=True)
class NumberLabels:
    """
    A query that labels numbers, whose first rule labels the odd ones "first".
    """

    number: Variable[int] = field(init=False)
    """
    The numbers that are labelled.
    """

    label: Variable[str] = field(init=False)
    """
    The labels that the rules conclude.
    """

    query: Query = field(init=False)
    """
    The query that holds the rules.
    """

    def __post_init__(self):
        self.number = variable(int, domain=[1, 2, 3, 4, 5, 6, 7])
        self.label = deduced_variable(str)
        self.query = set_of(self.number, self.label).where(self.is_one_of(1, 3, 5, 7))
        with self.query:
            add(self.label, "first")

    def is_one_of(self, *numbers: int) -> Comparator:
        """
        :param numbers: Some of the numbers.
        :return: The condition that the number is one of them.
        """
        return in_(self.number, list(numbers))

    def read_labels(self) -> dict[int, list[str]]:
        """
        :return: The sorted labels of each number that got one.
        """
        labels = {}
        for answer in self.query.evaluate():
            labels.setdefault(answer[self.number], []).append(answer[self.label])
        return {number: sorted(labels[number]) for number in sorted(labels)}


# %% one next rule


@pytest.mark.parametrize("is_in_block_of_next_rule", [False, True])
def test_alternative_after_or_in_the_block_of_a_next_rule_belongs_to_it(
    is_in_block_of_next_rule: bool,
):
    """
    The alternative concludes wherever the next rule does not hold, also where the first
    rule does, whether it is written after the block of the next rule or inside it.
    """
    labels = NumberLabels()
    with labels.query:
        with next_rule(labels.is_one_of(2, 3, 6, 7)) as rule_in_addition:
            add(labels.label, "next")
        with rule_in_addition if is_in_block_of_next_rule else nullcontext():
            with alternative(labels.is_one_of(4, 5, 6, 7)):
                add(labels.label, "other")

    assert labels.read_labels() == {
        1: ["first"],
        2: ["next"],
        3: ["first", "next"],
        4: ["other"],
        5: ["first", "other"],
        6: ["next"],
        7: ["first", "next"],
    }


def test_alternative_in_a_query_opened_again_belongs_to_the_last_next_rule():
    """
    An alternative added when the query is opened again belongs to the next rule written
    before.
    """
    labels = NumberLabels()
    with labels.query:
        with next_rule(labels.is_one_of(2, 3)):
            add(labels.label, "next")
    with labels.query:
        with alternative():
            add(labels.label, "other")

    assert labels.read_labels() == {
        1: ["first", "other"],
        2: ["next"],
        3: ["first", "next"],
        4: ["other"],
        5: ["first", "other"],
        6: ["other"],
        7: ["first", "other"],
    }


# %% chains of several rules


def test_alternative_before_a_next_rule_belongs_to_the_first_rule():
    """
    What is written after a next rule changes nothing in the chain of the first rule.
    """
    labels = NumberLabels()
    with labels.query:
        with alternative(labels.is_one_of(1, 2, 3)):
            add(labels.label, "instead of first")
        with next_rule(labels.is_one_of(2, 3)):
            add(labels.label, "next")
        with alternative(labels.is_one_of(1, 2)):
            add(labels.label, "instead of next")

    assert labels.read_labels() == {
        1: ["first", "instead of next"],
        2: ["instead of first", "next"],
        3: ["first", "next"],
        5: ["first"],
        7: ["first"],
    }


def test_later_alternative_concludes_where_no_rule_of_its_chain_does():
    """
    Several alternatives after a next rule are tried one after another, and a refinement
    of the next rule still replaces only its conclusion.
    """
    labels = NumberLabels()
    with labels.query:
        with next_rule(labels.is_one_of(1, 2)):
            add(labels.label, "next")
            with refinement(labels.is_one_of(2, 3)):
                add(labels.label, "refined")
        with alternative(labels.is_one_of(2, 3)):
            add(labels.label, "second")
        with alternative(labels.is_one_of(3, 4)):
            add(labels.label, "third")

    assert labels.read_labels() == {
        1: ["first", "next"],
        2: ["refined"],
        3: ["first", "second"],
        4: ["third"],
        5: ["first"],
        7: ["first"],
    }


def test_alternative_after_several_next_rules_belongs_to_the_last_one():
    """
    An earlier next rule neither keeps the alternative from concluding nor makes it
    conclude once more.
    """
    labels = NumberLabels()
    with labels.query:
        with next_rule(labels.is_one_of(2, 4)):
            add(labels.label, "second")
        with next_rule(labels.is_one_of(3, 4)):
            add(labels.label, "third")
        with alternative(labels.is_one_of(1, 2, 3, 4, 6)):
            add(labels.label, "other")

    assert labels.read_labels() == {
        1: ["first", "other"],
        2: ["other", "second"],
        3: ["first", "third"],
        4: ["second", "third"],
        5: ["first"],
        6: ["other"],
        7: ["first"],
    }


def test_alternative_in_the_block_of_an_earlier_next_rule_belongs_to_that_one():
    """
    Opening the block of an earlier next rule again adds the alternative to its chain,
    not to the last one.
    """
    labels = NumberLabels()
    with labels.query:
        with next_rule(labels.is_one_of(2)) as second_rule:
            add(labels.label, "second")
        with next_rule(labels.is_one_of(4)):
            add(labels.label, "third")
        with second_rule:
            with alternative(labels.is_one_of(2, 4)):
                add(labels.label, "instead of second")

    assert labels.read_labels() == {
        1: ["first"],
        2: ["second"],
        3: ["first"],
        4: ["instead of second", "third"],
        5: ["first"],
        7: ["first"],
    }
