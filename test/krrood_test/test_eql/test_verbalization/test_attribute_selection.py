"""
Tests for the sentence of a query that selects an attribute: it says the query's whole
condition, as the sentence of a query that selects a variable does.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.factories import (
    a,
    an,
    and_,
    entity,
    or_,
    set_of,
    the,
    variable,
    variable_from,
)
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.verbalization._example_domain import Mission, Robot
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ...dataset.department_and_employee import Department, Employee

# %% fixtures


@pytest.fixture
def employee() -> Employee:
    """
    :return: The variable whose attributes the queries select.
    """
    return variable(Employee, [])


@pytest.fixture
def well_paid_department(employee: Employee) -> Query:
    """
    :return: A query that selects an attribute and restricts another one of its owner.
    """
    return entity(employee.department).where(employee.salary > 4)


# %% where the condition is stated


def test_condition_on_the_owner_of_the_selected_attribute(well_paid_department: Query):
    assert verbalize_expression(a(well_paid_department)) == (
        "Find the department of an Employee such that the salary of the Employee "
        "is greater than 4"
    )


def test_one_attribute_reads_the_same_alone_and_as_a_set(
    employee: Employee, well_paid_department: Query
):
    selected_as_set = set_of(employee.department).where(employee.salary > 4)
    assert verbalize_expression(a(well_paid_department)) == verbalize_expression(
        a(selected_as_set)
    )


def test_condition_on_the_selected_attribute(employee: Employee):
    query = a(entity(employee.salary).where(employee.salary > 4))
    assert verbalize_expression(query) == (
        "Find the salary of an Employee such that the salary of the Employee "
        "is greater than 4"
    )


def test_condition_on_another_variable(employee: Employee):
    department = variable(Department, [])
    query = a(entity(employee.salary).where(department.name == "Sales"))
    assert verbalize_expression(query) == (
        "Find the salary of an Employee such that the name of a Department is 'Sales'"
    )


def test_condition_on_the_owner_of_a_chained_attribute():
    mission = variable(Mission, [])
    query = a(entity(mission.assigned_to.name).where(mission.priority > 4))
    assert verbalize_expression(query) == (
        "Find the name of the Robot to which a Mission is assigned such that "
        "the priority of the Mission is greater than 4"
    )


# %% the shape of the condition


def test_every_conjunct_is_stated(employee: Employee):
    query = a(
        entity(employee.department).where(
            and_(employee.salary > 4, employee.name == "Ada")
        )
    )
    assert verbalize_expression(query) == (
        "Find the department of an Employee such that the salary of the Employee "
        "is greater than 4, and the name of the Employee is 'Ada'"
    )


def test_every_disjunct_is_stated(employee: Employee):
    query = a(
        entity(employee.department).where(
            or_(employee.salary > 4, employee.name == "Ada")
        )
    )
    assert verbalize_expression(query) == (
        "Find the department of an Employee such that the salary of the Employee "
        "is greater than 4, or the name of the Employee is 'Ada'"
    )


# %% the rest of the query


def test_unique_result_keeps_the_condition(
    employee: Employee, well_paid_department: Query
):
    unrestricted = verbalize_expression(the(entity(employee.department)))
    assert verbalize_expression(the(well_paid_department)) == (
        f"{unrestricted} such that the salary of an Employee is greater than 4"
    )


def test_ordered_results_keep_the_condition(
    employee: Employee, well_paid_department: Query
):
    query = a(well_paid_department.ordered_by(variable=employee.salary))
    assert verbalize_expression(query) == (
        "Report the department of an Employee such that the salary of the Employee "
        "is greater than 4, ordered by the salary of the Employee "
        "from lowest to highest"
    )


def test_limited_results_keep_the_condition(
    employee: Employee, well_paid_department: Query
):
    unrestricted = verbalize_expression(a(entity(employee.department).limit(n=3)))
    assert verbalize_expression(a(well_paid_department.limit(n=3))) == (
        f"{unrestricted} such that the salary of an Employee is greater than 4"
    )


def test_nested_query_keeps_the_condition(employee: Employee):
    robot = variable(Robot, [])
    names = an(entity(employee.name).where(employee.salary > 4))
    query = a(entity(robot).where(robot.name == names))
    assert verbalize_expression(query) == (
        "Find a Robot whose name is a Text where the salary of an Employee "
        "is greater than 4"
    )


def test_nested_query_states_its_condition_once(employee: Employee):
    name = variable_from(an(entity(employee.name).where(employee.salary > 4)))
    query = a(entity(name).where(name == "Ada"))
    assert verbalize_expression(query) == (
        "Find a Text where the salary of an Employee is greater than 4 "
        "such that the Text is 'Ada'"
    )
