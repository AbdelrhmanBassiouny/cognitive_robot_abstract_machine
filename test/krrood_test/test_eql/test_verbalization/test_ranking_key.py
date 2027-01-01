"""
Tests for the sentence of an ordered query with a limit: it says what the results are
ordered by, in the selection where the key belongs to it and in an *"ordered by …"*
clause otherwise.
"""

from __future__ import annotations

import pytest

import krrood.entity_query_language.factories as eql
from krrood.entity_query_language.factories import a, entity, set_of, variable
from krrood.entity_query_language.verbalization._example_domain import Robot
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ...dataset.department_and_employee import Employee

# %% fixtures


@pytest.fixture
def employee() -> Employee:
    """
    :return: The variable the queries select from.
    """
    return variable(Employee, [])


@pytest.fixture
def robot() -> Robot:
    """
    :return: A second variable to order by.
    """
    return variable(Robot, [])


# %% the key belongs to another variable


def test_results_ordered_by_another_variable(employee: Employee, robot: Robot):
    query = entity(employee).ordered_by(variable=robot.battery, descending=True)
    assert verbalize_expression(a(query.limit(n=3))) == (
        "Find the first three Employees ordered by the battery of a Robot from highest "
        "to lowest"
    )


def test_one_result_ordered_by_another_variable(employee: Employee, robot: Robot):
    query = entity(employee).ordered_by(variable=robot.battery)
    assert verbalize_expression(a(query.limit(n=1))) == (
        "Find the first Employee ordered by the battery of a Robot from lowest to highest"
    )


def test_ordering_follows_the_condition(employee: Employee, robot: Robot):
    query = (
        entity(employee)
        .where(employee.salary > 4)
        .ordered_by(variable=robot.battery, descending=True)
    )
    assert verbalize_expression(a(query.limit(n=3))) == (
        "Find the first three Employees whose salaries are greater than 4, ordered by "
        "the battery of a Robot from highest to lowest"
    )


def test_tuples_of_one_variable_ordered_by_another(employee: Employee, robot: Robot):
    query = set_of(employee.department).ordered_by(
        variable=robot.battery, descending=True
    )
    assert verbalize_expression(a(query.limit(n=3))) == (
        "Report, for the first three Employees, their department ordered by the "
        "battery of a Robot from highest to lowest"
    )


# %% the key is no column of the tuple


def test_tuples_ordered_by_an_unreported_attribute(employee: Employee):
    query = (
        set_of(employee.department)
        .where(employee.salary > 4)
        .ordered_by(variable=employee.salary, descending=True)
    )
    assert verbalize_expression(a(query.limit(n=3))) == (
        "Find the first three (the department of an Employee) such that the salary of "
        "the Employee is greater than 4, ordered by the salary of the Employee from "
        "highest to lowest"
    )


def test_groups_ordered_by_an_unreported_aggregate(employee: Employee):
    query = (
        set_of(employee.department, eql.sum(employee.salary))
        .grouped_by(employee.department)
        .ordered_by(variable=eql.count(employee), descending=True)
    )
    assert verbalize_expression(a(query.limit(n=2))).endswith(
        " ordered by the number of Employees from highest to lowest"
    )


# %% the selection already says the key


def test_tuples_ordered_by_a_column(employee: Employee, robot: Robot):
    query = set_of(employee.name, robot.name).ordered_by(variable=robot.name)
    assert verbalize_expression(a(query.limit(n=2))) == (
        "Find the bottom two (the name of an Employee, the name of a Robot)"
    )
