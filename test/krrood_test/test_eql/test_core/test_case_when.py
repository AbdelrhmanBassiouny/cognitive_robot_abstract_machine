"""
Evaluating ``case_when``, a value chosen by a condition, in Python.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from krrood.entity_query_language.factories import (
    a,
    and_,
    case_when,
    entity,
    not_,
    set_of,
    sum,
    variable,
)

# %% bodies of two groups


@dataclass(kw_only=True, eq=False)
class SizedBody:
    """
    A body with a size that conditions can choose by.
    """

    group: str
    """
    The name shared by the bodies that are grouped together.
    """

    size: int
    """
    How large the body is.
    """


@pytest.fixture
def bodies() -> list[SizedBody]:
    """
    :return: Two bodies of size ten and one larger body in one group, and one smaller
        body in another.
    """
    return [
        SizedBody(group="first", size=10),
        SizedBody(group="first", size=10),
        SizedBody(group="first", size=20),
        SizedBody(group="second", size=5),
    ]


# %% the chosen branch


def test_the_condition_chooses_the_branch_for_every_object(bodies):
    body = variable(SizedBody, domain=bodies)
    chosen = case_when(body.size == 10, body.group, "another size")

    values = [result[chosen] for result in a(set_of(body, chosen)).evaluate()]

    assert values == ["first", "first", "another size", "another size"]


def test_a_negated_condition_chooses_the_other_branch(bodies):
    body = variable(SizedBody, domain=bodies)
    chosen = case_when(not_(body.size == 10), 1, 0)

    values = [result[chosen] for result in a(set_of(body, chosen)).evaluate()]

    assert values == [0, 0, 1, 1]


def test_a_false_condition_without_an_else_value_gives_none(bodies):
    body = variable(SizedBody, domain=bodies)
    chosen = case_when(body.size == 10, 1)

    values = [result[chosen] for result in a(set_of(body, chosen)).evaluate()]

    assert values == [1, 1, None, None]


def test_a_chosen_condition_gives_its_truth(bodies):
    body = variable(SizedBody, domain=bodies)
    is_large_in_first = and_(body.group == "first", body.size > 10)
    chosen = case_when(body.size > 5, is_large_in_first, True)

    found = a(entity(body)).where(chosen).tolist()

    assert found == [bodies[2], bodies[3]]


# %% aggregating the chosen values


def test_chosen_values_are_aggregated_for_each_group(bodies):
    body = variable(SizedBody, domain=bodies)
    count_of_size_ten = sum(case_when(body.size == 10, 1, 0))
    query = a(set_of(body.group, count_of_size_ten)).grouped_by(body.group)

    counts = {
        result[body.group]: result[count_of_size_ten] for result in query.evaluate()
    }

    assert counts == {"first": 2, "second": 0}
