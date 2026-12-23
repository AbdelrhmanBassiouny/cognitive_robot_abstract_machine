"""
Tests for the sentence of a grouped query: it says which groups the query keeps,
whatever the query reports about them.
"""

from __future__ import annotations

import pytest

import krrood.entity_query_language.factories as eql
from krrood.entity_query_language.factories import a, entity, set_of, variable
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ...dataset.department_and_employee import Employee

# %% fixtures


@pytest.fixture
def employee() -> Employee:
    """
    :return: The variable the queries group.
    """
    return variable(Employee, [])


# %% only the groups are reported


@pytest.mark.parametrize("select", [entity, set_of])
def test_restriction_of_the_reported_groups(employee: Employee, select):
    query = a(
        select(employee.department)
        .grouped_by(employee.department)
        .having(eql.count(employee) > 4)
    )
    assert verbalize_expression(query) == (
        "Report the distinct departments whose number of Employees is greater than 4"
    )


def test_restriction_of_groups_with_two_keys(employee: Employee):
    query = a(
        set_of(employee.department, employee.name)
        .grouped_by(employee.department, employee.name)
        .having(eql.average(employee.salary) > 4)
    )
    assert verbalize_expression(query) == (
        "Report the distinct departments and names whose average of salaries of "
        "Employees is greater than 4"
    )


def test_restriction_of_the_groups_comes_before_the_condition_and_the_ordering(
    employee: Employee,
):
    query = a(
        set_of(employee.department)
        .where(employee.salary > 3)
        .grouped_by(employee.department)
        .having(eql.count(employee) > 4)
        .ordered_by(variable=employee.department)
    )
    assert verbalize_expression(query) == (
        "Report the distinct departments whose number of Employees is greater than 4 "
        "such that the salary of the Employee is greater than 3, ordered by the "
        "department of the Employee from lowest to highest"
    )


# %% the best few groups are reported


def test_restriction_of_ranked_groups(employee: Employee):
    total = eql.sum(employee.salary)
    query = a(
        set_of(employee.department, total)
        .grouped_by(employee.department)
        .having(eql.count(employee) > 4)
        .ordered_by(variable=total, descending=True)
        .limit(n=2)
    )
    assert verbalize_expression(query) == (
        "Find the top two (the department of an Employee, the sum of salaries of "
        "Employees) where the number of Employees is greater than 4"
    )
