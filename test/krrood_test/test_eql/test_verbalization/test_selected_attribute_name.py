"""
Tests for the noun that names a selected attribute: it says the attribute and its owner,
whatever quantifier, limit or enclosing query it is selected by.
"""

from __future__ import annotations

import pytest
from typing_extensions import Callable

import krrood.entity_query_language.factories as eql
from krrood.entity_query_language.factories import a, an, entity, the, variable
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.verbalization._example_domain import Mission, Robot
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ...dataset.department_and_employee import Employee

# %% fixtures


@pytest.fixture
def employee() -> Employee:
    """
    :return: The variable the queries select an attribute of.
    """
    return variable(Employee, [])


@pytest.fixture
def mission() -> Mission:
    """
    :return: A variable with an attribute that reads as a verb.
    """
    return variable(Mission, [])


# %% uniqueness


def test_unique_attribute(employee: Employee):
    assert verbalize_expression(the(entity(employee.department))) == (
        "Find the unique department of an Employee"
    )


def test_unique_attribute_that_reads_as_a_verb(mission: Mission):
    assert verbalize_expression(the(entity(mission.assigned_to))) == (
        "Find the unique Robot to which a Mission is assigned"
    )


# %% limits


def test_first_attributes(employee: Employee):
    assert verbalize_expression(a(entity(employee.department).limit(n=3))) == (
        "Find the first three departments of Employees"
    )


def test_top_attributes_by_another_attribute_of_the_owner(employee: Employee):
    query = entity(employee.department).ordered_by(
        variable=employee.salary, descending=True
    )
    assert verbalize_expression(a(query.limit(n=3))) == (
        "Find the top three departments of Employees by salary"
    )


def test_attribute_of_the_owner_with_the_highest_value(employee: Employee):
    query = entity(employee.department).ordered_by(
        variable=employee.salary, descending=True
    )
    assert verbalize_expression(a(query.limit(n=1))) == (
        "Find the department of an Employee with the highest salary"
    )


def test_top_attributes_reached_through_a_verb(mission: Mission):
    query = entity(mission.assigned_to.name).ordered_by(
        variable=mission.priority, descending=True
    )
    assert verbalize_expression(a(query.limit(n=3))) == (
        "Find the top three names of the Robots to which Missions are assigned by "
        "priority"
    )


# %% selection inside another query


def test_nested_attribute(employee: Employee):
    robot = variable(Robot, [])
    query = an(entity(robot).where(robot.name == an(entity(employee.name))))
    assert verbalize_expression(query) == (
        "Find a Robot whose name is the name of an Employee"
    )


def test_nested_unique_attribute(employee: Employee):
    robot = variable(Robot, [])
    query = an(entity(robot).where(robot.name == the(entity(employee.name))))
    assert verbalize_expression(query) == (
        "Find a Robot whose name is the unique name of an Employee"
    )


# %% aggregations


@pytest.mark.parametrize(
    "limit_or_quantify", [the, lambda query: a(query.limit(n=1))], ids=["the", "limit"]
)
def test_aggregation_is_named_by_what_it_computes(
    employee: Employee, limit_or_quantify: Callable[[Query], Query]
):
    query = limit_or_quantify(entity(eql.count(employee)))
    assert verbalize_expression(query) == "Find the number of Employees"
