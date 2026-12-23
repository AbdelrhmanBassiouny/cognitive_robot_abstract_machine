"""
Tests for the noun a limited query reads as inside another query: it says how many
results the query keeps and what ranks them.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.factories import (
    a,
    an,
    contains,
    entity,
    in_,
    variable,
)
from krrood.entity_query_language.verbalization._example_domain import (
    Mission,
    Robot,
    Task,
    Worker,
)
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ...dataset.department_and_employee import Employee

# %% fixtures


@pytest.fixture
def employee() -> Employee:
    """
    :return: The variable the nested queries select from.
    """
    return variable(Employee, [])


@pytest.fixture
def robot() -> Robot:
    """
    :return: The variable the enclosing queries select.
    """
    return variable(Robot, [])


# %% one result


def test_attribute_of_the_best_result(employee: Employee, robot: Robot):
    best_paid = (
        entity(employee.name)
        .ordered_by(variable=employee.salary, descending=True)
        .limit(n=1)
    )
    assert verbalize_expression(
        a(entity(robot).where(robot.name == an(best_paid)))
    ) == ("Find a Robot whose name is the name of an Employee with the highest salary")


def test_variable_with_the_lowest_attribute():
    worker, task = variable(Worker, []), variable(Task, [])
    first_task = a(entity(task).ordered_by(variable=task.name).limit(n=1))
    assert verbalize_expression(
        a(entity(worker).where(contains(worker.tasks, first_task)))
    ) == ("Find a Worker whose tasks contains the Task with the lowest name")


def test_query_that_only_selects_a_limited_query(employee: Employee):
    best_paid = an(
        entity(employee)
        .where(employee.salary > 4)
        .ordered_by(variable=employee.salary, descending=True)
        .limit(n=1)
    )
    assert verbalize_expression(a(entity(best_paid))) == (
        "Find the Employee with the highest salary whose salary is greater than 4"
    )


# %% several results


def test_first_results_without_an_ordering():
    worker, task = variable(Worker, []), variable(Task, [])
    query = a(entity(worker).where(contains(worker.tasks, a(entity(task).limit(n=2)))))
    assert verbalize_expression(query) == (
        "Find a Worker whose tasks contains the first two Tasks"
    )


def test_condition_agrees_with_several_results(employee: Employee):
    best_paid = an(
        entity(employee)
        .where(employee.salary > 4)
        .ordered_by(variable=employee.salary, descending=True)
        .limit(n=3)
    )
    assert verbalize_expression(a(entity(best_paid))) == (
        "Find the top three Employees by salary whose salaries are greater than 4"
    )


def test_ordering_by_another_variable_is_said(employee: Employee, robot: Robot):
    names = (
        entity(employee.name)
        .ordered_by(variable=variable(Mission, []).priority)
        .limit(n=2)
    )
    text = verbalize_expression(a(entity(robot).where(in_(robot.name, an(names)))))
    assert (
        " two names of Employees ordered by the priority of a Mission from lowest to "
        "highest contains its name"
    ) in text
