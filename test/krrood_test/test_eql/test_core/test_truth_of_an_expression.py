"""
Only an evaluation answers whether an expression holds, so an expression read as true or
false by Python itself is refused instead of counting as true.
"""

import numpy
import pytest

from krrood.entity_query_language.exceptions import ExpressionHasNoTruthValue
from krrood.entity_query_language.factories import (
    a,
    add,
    and_,
    deduced_variable,
    entity,
    not_,
    set_of,
    sum as sum_,
    variable,
    variable_from,
)

from ...dataset.semantic_world_like_classes import Body

# %% what Python itself asks


def test_chained_comparison_is_refused():
    """
    Python reads ``0 < x < 20`` as ``(0 < x) and (x < 20)`` and would keep only the
    second comparison.
    """
    number = variable(int, domain=[-5, 10, 30])
    with pytest.raises(ExpressionHasNoTruthValue):
        entity(number).where(0 < number < 20)


def test_comparisons_combined_as_conditions_keep_both():
    number = variable(int, domain=[-5, 10, 30])
    query = entity(number).where(and_(0 < number, number < 20))
    assert query.tolist() == [10]


@pytest.mark.parametrize(
    "ask",
    [
        lambda expression: expression and 1,
        lambda expression: expression or 1,
        lambda expression: not expression,
        lambda expression: 1 if expression else 2,
        lambda expression: any([expression]),
    ],
    ids=["and", "or", "not", "if", "any"],
)
@pytest.mark.parametrize(
    "build",
    [
        lambda body: body,
        lambda body: body.size,
        lambda body: body.size == 1,
        lambda body: not_(body.size == 1),
        lambda body: sum_(body.size),
        lambda body: entity(body),
        lambda body: set_of(body, body.size),
        lambda body: a(Body)(name="Body1"),
    ],
    ids=[
        "variable",
        "attribute",
        "comparison",
        "negation",
        "aggregation",
        "entity",
        "set_of",
        "match",
    ],
)
def test_every_kind_of_expression_is_refused(build, ask):
    expression = build(variable(Body, domain=[]))
    with pytest.raises(ExpressionHasNoTruthValue):
        ask(expression)


def test_error_carries_the_expression():
    body = variable(Body, domain=[])
    with pytest.raises(ExpressionHasNoTruthValue) as raised:
        bool(body)
    assert raised.value.expression is body


def test_comparing_lists_of_different_expressions_is_refused():
    """
    Comparing two lists asks whether their elements are equal, which counted as true for
    any two expressions.
    """
    body = variable(Body, domain=[])
    with pytest.raises(ExpressionHasNoTruthValue):
        [body.name] == [body.size]


# %% expressions as the values of a query


def test_expression_as_a_value_satisfies_a_condition_as_any_object_does():
    size = variable(Body, domain=[]).size
    value = variable_from([size, None])
    [found] = entity(value).where(value).tolist()
    assert found is size


def test_comparison_of_two_expression_values_is_refused():
    """
    Comparing the values builds a comparison, which answers nothing and counted as true
    for two different expressions.
    """
    body = variable(Body, domain=[])
    left, right = variable_from([body.name]), variable_from([body.size])
    query = entity(left).where(left == right)
    with pytest.raises(ExpressionHasNoTruthValue):
        query.tolist()


def test_array_without_one_truth_value_is_refused_as_a_condition():
    """
    Comparing an array answers for each of its elements, which is no single answer for
    the row.
    """
    values = variable(numpy.ndarray, domain=[numpy.array([5, 9])])
    with pytest.raises(ValueError):
        entity(values).where(values < 3).tolist()


# %% matches


def test_attribute_of_a_resolved_match_keeps_its_variable():
    match = a(Body)(name="Body1")
    match.resolve()
    [attribute_match] = match._matches_with_variables_
    assert attribute_match._symbolic_expression_ is attribute_match._variable_


def test_match_resolves_inside_a_given_parent():
    parent, nested = a(Body)(name="Body1"), a(Body)(name="Body2")
    nested.resolve(parent=parent)
    assert nested._parent_ is parent


# %% results of an evaluation


def test_results_of_different_variables_are_different():
    """
    Two results are equal only when the same expression produced them.
    """
    [first] = variable(int, domain=[7])._evaluate_()
    [second] = variable(int, domain=[7])._evaluate_()
    second.bindings = first.bindings
    assert first != second


def test_conclusions_of_one_value_are_the_same_conclusion():
    """
    Whether two conclusions are the same is decided without reading the truth of the
    value they conclude.
    """
    number, label = variable(int, domain=[1, 2]), deduced_variable(int)
    query = set_of(number, label).where(number > 1)
    with query:
        add(label, number)
        add(label, number)
    assert [tuple(row.values()) for row in query.tolist()] == [(2, 2)]
