"""
One branch of a rule tree gives a variable one value per case, so two different values
are a conflict to resolve, and several answers are asked for with ``next_rule``.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.exceptions import ConflictingConclusions
from krrood.entity_query_language.factories import (
    add,
    alternative,
    deduced_variable,
    next_rule,
    refinement,
    set_of,
    variable,
    variable_from,
)
from krrood.entity_query_language.query.query import SetOf

# %% helpers


@pytest.fixture
def number() -> Variable[int]:
    """
    A variable that takes the numbers 1, 2 and 3.
    """
    return variable(int, domain=[1, 2, 3])


@pytest.fixture
def label() -> Variable[str]:
    """
    A variable that only the rules give a value.
    """
    return deduced_variable(str)


def rows_of(query: SetOf) -> list[tuple]:
    """
    :param query: A query for several values.
    :return: The values of each of its rows, in the order the query selects them.
    """
    return [tuple(row.values()) for row in query.tolist()]


# %% different values


def test_two_values_for_one_variable_are_a_conflict(number, label):
    condition = number > 1
    query = set_of(number, label).where(condition)
    with query:
        add(label, "first")
        add(label, "second")
    with pytest.raises(ConflictingConclusions) as raised:
        query.tolist()

    conflict = raised.value
    assert conflict.case[number] == 2
    assert conflict.branch is condition
    assert conflict.variable is label
    assert (conflict.first_value, conflict.second_value) == ("first", "second")


def test_conflict_names_the_refinement_whose_conclusions_disagree(number, label):
    exception = number == 3
    query = set_of(number, label).where(number > 1)
    with query:
        add(label, "default")
        with refinement(exception):
            add(label, "first")
            add(label, "second")
    with pytest.raises(ConflictingConclusions) as raised:
        query.tolist()

    assert raised.value.case[number] == 3
    assert raised.value.branch is exception


def test_values_are_compared_for_each_case(number, label):
    """
    Conclusions that agree for one case can disagree for the next.
    """
    query = set_of(number, label).where(number > 1)
    with query:
        add(label, number)
        add(label, 2)
    rows = iter(query.evaluate())

    assert tuple(next(rows).values()) == (2, 2)
    with pytest.raises(ConflictingConclusions) as raised:
        next(rows)
    assert raised.value.case[number] == 3


def test_refinement_decides_the_cases_it_covers(number, label):
    query = set_of(number, label).where(number > 1)
    with query:
        add(label, "first")
        add(label, "second")
        with refinement(number > 1):
            add(label, "decided")

    assert rows_of(query) == [(2, "decided"), (3, "decided")]


def test_different_expressions_as_values_are_a_conflict(number, label):
    """
    Expressions concluded as values disagree unless they are the same expression.
    """
    first, second = number + 1, number + 2
    query = set_of(number, label).where(number == 1)
    with query:
        add(label, variable_from([first]))
        add(label, variable_from([second]))
    with pytest.raises(ConflictingConclusions) as raised:
        query.tolist()

    assert raised.value.first_value is first
    assert raised.value.second_value is second


# %% values that do not conflict


def test_equal_values_agree(number, label):
    query = set_of(number, label).where(number > 1)
    with query:
        add(label, number)
        add(label, number * 1)

    assert rows_of(query) == [(2, 2), (3, 3)]


def test_next_rule_gives_every_answer(number, label):
    query = set_of(number, label).where(number > 2)
    with query:
        add(label, "first")
        with next_rule(number > 1):
            add(label, "second")

    assert rows_of(query) == [(3, "first"), (2, "second"), (3, "second")]


def test_branches_that_exclude_each_other_do_not_conflict(number, label):
    query = set_of(number, label).where(number > 2)
    with query:
        add(label, "large")
        with alternative(number > 1):
            add(label, "middle")

    assert rows_of(query) == [(2, "middle"), (3, "large")]


# %% order of the conclusions


def test_conclusions_are_drawn_in_the_order_they_were_written(number):
    """
    A conclusion can build on the value an earlier one gave.
    """
    variables = [deduced_variable(int) for _ in range(8)]
    query = set_of(number, *variables).where(number == 1)
    with query:
        add(variables[0], number)
        for earlier, later in zip(variables, variables[1:]):
            add(later, earlier)

    assert rows_of(query) == [(1,) * 9]
