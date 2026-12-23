"""
Tests that every evaluation of a query reads its domain as it is at that evaluation, so
objects added after an earlier evaluation are found.
"""

from __future__ import annotations

from collections.abc import Callable
from typing_extensions import Any

import pytest

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.factories import a, an, entity, variable
from ...dataset.example_classes import KRROODPosition


# %% a domain that grows between two evaluations


@pytest.mark.parametrize(
    "create_query",
    [
        pytest.param(lambda positions: a(KRROODPosition)(y=0.0), id="match"),
        pytest.param(
            lambda positions: variable(KRROODPosition, domain=None), id="variable"
        ),
        pytest.param(
            lambda positions: an(entity(a(KRROODPosition)(y=0.0))), id="nested match"
        ),
        pytest.param(
            lambda positions: a(KRROODPosition).from_(domain=positions),
            id="match over a list",
        ),
    ],
)
def test_a_later_evaluation_finds_an_instance_added_since(
    create_query: Callable[[list[KRROODPosition]], SymbolicExpression],
):
    positions = [KRROODPosition(x=1.0, y=0.0, z=0.0)]
    query = create_query(positions)
    assert query.tolist() == positions

    positions.append(KRROODPosition(x=2.0, y=0.0, z=0.0))

    assert query.tolist() == positions


# %% domains that keep what they read


def test_a_one_shot_domain_keeps_its_values_for_a_later_evaluation():
    numbers = [1, 2]
    query = variable(int, domain=iter(numbers))
    assert query.tolist() == numbers

    assert query.tolist() == numbers


def test_an_evaluation_inside_a_running_one_leaves_the_domain_of_the_running_one():
    numbers = [1, 2, 3]
    query = variable(int, domain=numbers)

    pairs: list[tuple[Any, list[Any]]] = [
        (number, query.tolist()) for number in query.evaluate()
    ]

    assert pairs == [(number, numbers) for number in numbers]
