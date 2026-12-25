"""
Tests that each side of a disjunction counts on its own: a variable that only one side
uses has to have a value only for that side.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from typing_extensions import Callable

from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.factories import (
    ConditionType,
    add,
    alternative,
    and_,
    deduced_variable,
    entity,
    not_,
    or_,
    set_of,
    variable,
)

# %% variables


@dataclass(kw_only=True)
class NumberVariables:
    """
    The variables the conditions are written over.
    """

    number: Variable[int] = field(default_factory=lambda: variable(int, domain=[1, 2]))
    """
    The number that is asked for.
    """

    other: Variable[int] = field(default_factory=lambda: variable(int, domain=[1, 5]))
    """
    Another number.
    """

    missing: Variable[int] = field(default_factory=lambda: variable(int, domain=[]))
    """
    A number that has no value at all.
    """


ConditionFactory = Callable[[NumberVariables], ConditionType]
"""
What builds a condition over the variables.
"""


@pytest.fixture
def variables() -> NumberVariables:
    """
    :return: Variables of their own for each test.
    """
    return NumberVariables()


# %% a side without any value


@pytest.mark.parametrize(
    ["build_side", "build_other_side", "expected_numbers"],
    [
        pytest.param(
            lambda variables: variables.missing == variables.number,
            lambda variables: variables.number > 0,
            [1, 2],
            id="comparison",
        ),
        pytest.param(
            lambda variables: not_(variables.missing == variables.number),
            lambda variables: variables.number > 1,
            [2],
            id="negated comparison",
        ),
        pytest.param(
            lambda variables: and_(
                variables.number > 1, variables.missing == variables.number
            ),
            lambda variables: variables.number > 0,
            [1, 2],
            id="conjunction that fails before for one number",
        ),
        pytest.param(
            lambda variables: or_(
                variables.number > 1, variables.missing == variables.number
            ),
            lambda variables: variables.number > 0,
            [1, 2],
            id="disjunction that holds for one number",
        ),
    ],
)
@pytest.mark.parametrize("is_written_first", [True, False])
def test_side_without_a_value_leaves_the_other_side_as_it_is(
    variables: NumberVariables,
    build_side: ConditionFactory,
    build_other_side: ConditionFactory,
    expected_numbers: list[int],
    is_written_first: bool,
):
    """
    A side whose variable has no value does not hold, whatever the order of the sides.
    """
    sides = [build_side(variables), build_other_side(variables)]
    if not is_written_first:
        sides.reverse()

    assert entity(variables.number).where(or_(*sides)).tolist() == expected_numbers


@pytest.mark.parametrize(
    ["connective", "expected_numbers"],
    [
        pytest.param(or_, [1], id="disjunction"),
        pytest.param(and_, [1, 2], id="conjunction"),
    ],
)
@pytest.mark.parametrize("is_written_first", [True, False])
def test_side_without_a_value_is_false_in_a_negation(
    variables: NumberVariables,
    connective: Callable[..., ConditionType],
    expected_numbers: list[int],
    is_written_first: bool,
):
    """
    A negation holds where its operand is false, whatever the order of the sides.
    """
    sides = [variables.missing == variables.number, variables.number > 1]
    if not is_written_first:
        sides.reverse()

    query = entity(variables.number).where(not_(connective(*sides)))

    assert query.tolist() == expected_numbers


def test_side_without_a_value_between_two_others(variables: NumberVariables):
    """
    Every side of a longer disjunction is tried.
    """
    condition = or_(
        variables.number > 1,
        variables.missing == variables.number,
        variables.number == 1,
    )

    assert entity(variables.number).where(condition).tolist() == [1, 2]


def test_alternative_concludes_where_a_variable_of_the_first_rule_has_no_value(
    variables: NumberVariables,
):
    """
    A first rule that cannot hold leaves every case to its alternative.
    """
    label = deduced_variable(str)
    query = set_of(variables.number, label).where(variables.missing == variables.number)
    with query:
        add(label, "first")
        with alternative(variables.number > 0):
            add(label, "other")

    assert [
        (answer[variables.number], answer[label]) for answer in query.evaluate()
    ] == [(1, "other"), (2, "other")]


# %% variables used by more than one side


@pytest.mark.parametrize("is_written_first", [True, False])
def test_variable_without_a_value_that_is_asked_for_gives_no_row(
    variables: NumberVariables, is_written_first: bool
):
    """
    A row needs a value for everything that is asked for.
    """
    sides = [variables.missing == variables.number, variables.number > 0]
    if not is_written_first:
        sides.reverse()

    query = set_of(variables.number, variables.missing).where(or_(*sides))

    assert query.tolist() == []


def test_variable_without_a_value_on_both_sides_holds_on_neither(
    variables: NumberVariables,
):
    """
    There is no value that either side could hold for.
    """
    condition = or_(
        variables.missing == variables.number, variables.missing > variables.number
    )

    assert entity(variables.number).where(condition).tolist() == []


@pytest.mark.parametrize("is_written_first", [True, False])
def test_variable_without_a_value_outside_the_disjunction_is_needed(
    variables: NumberVariables, is_written_first: bool
):
    """
    A condition beside the disjunction that uses the variable cannot hold.
    """
    conditions = [
        or_(variables.missing == variables.number, variables.number > 0),
        variables.missing > 0,
    ]
    if not is_written_first:
        conditions.reverse()

    assert entity(variables.number).where(*conditions).tolist() == []


def test_variable_on_both_sides_has_one_value_for_both(variables: NumberVariables):
    """
    The second side is tried for the value that the first one does not hold for.
    """
    query = set_of(variables.number, variables.other).where(
        or_(
            variables.other == variables.number,
            and_(variables.other > 4, variables.number > 1),
        )
    )

    assert [
        (answer[variables.number], answer[variables.other])
        for answer in query.evaluate()
    ] == [(1, 1), (2, 5)]


def test_variable_used_outside_the_disjunction_has_one_value_for_all_uses(
    variables: NumberVariables,
):
    """
    The value that a side holds for is the one the condition beside it is about.
    """
    query = entity(variables.number).where(
        or_(variables.other == variables.number, variables.number > 1),
        variables.other > 4,
    )

    assert query.tolist() == [2]
