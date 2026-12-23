"""
Tests for the sentence of an aggregation used as a value: it says everything that
restricts what is aggregated.
"""

from __future__ import annotations

import pytest

import krrood.entity_query_language.factories as eql
from krrood.entity_query_language.factories import a, entity, variable
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.verbalization._example_domain import Mission, Robot
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ...dataset.department_and_employee import Employee

# %% fixtures


@pytest.fixture
def robot() -> Robot:
    """
    :return: The variable whose battery is compared with the aggregation.
    """
    return variable(Robot, [])


@pytest.fixture
def employee() -> Employee:
    """
    :return: The variable that is aggregated.
    """
    return variable(Employee, [])


@pytest.fixture
def mission() -> Mission:
    """
    :return: An aggregated variable that is related to a robot.
    """
    return variable(Mission, [])


def comparison_sentence(robot: Robot, aggregation: Query) -> str:
    """
    :param robot: The variable whose battery is compared.
    :param aggregation: The query that selects the aggregation.
    :return: The sentence of a query for robots whose battery equals the aggregation.
    """
    return verbalize_expression(a(entity(robot).where(robot.battery == a(aggregation))))


# %% an aggregation of a whole variable


def test_condition_of_a_counted_variable(robot: Robot, employee: Employee):
    aggregation = entity(eql.count(employee)).where(employee.salary > 4)
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the number of Employees "
        "whose salary is greater than 4"
    )


def test_condition_that_compares_a_counted_variable_with_the_outer_one(
    robot: Robot, employee: Employee
):
    aggregation = entity(eql.count(employee)).where(employee.name == robot.name)
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the number of Employees "
        "whose name is the name of the Robot"
    )


def test_condition_of_an_aggregated_number(robot: Robot):
    number = variable(int, [])
    aggregation = entity(eql.max(number)).where(number > 4)
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the maximum of an Integer "
        "such that the Integer is greater than 4"
    )


def test_condition_of_a_count_of_everything(robot: Robot, employee: Employee):
    aggregation = entity(eql.count_all()).where(employee.salary > 4)
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to count of all "
        "such that the salary of an Employee is greater than 4"
    )


def test_group_restriction_of_a_counted_variable(robot: Robot, employee: Employee):
    aggregation = (
        entity(eql.count(employee))
        .grouped_by(employee.department)
        .having(eql.sum(employee.salary) > 3)
    )
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the number of Employees "
        "where the sum of salaries of Employees is greater than 3"
    )


# %% a relation to another variable


def test_relation_of_a_counted_variable(robot: Robot, mission: Mission):
    aggregation = entity(eql.count(mission)).where(mission.assigned_to == robot)
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the number of Missions "
        "that is assigned to the Robot"
    )


def test_relation_of_the_owner_of_an_aggregated_attribute(
    robot: Robot, mission: Mission
):
    aggregation = entity(eql.sum(mission.priority)).where(mission.assigned_to == robot)
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the sum of priorities among Missions "
        "that is assigned to the Robot"
    )


def test_two_relations_of_a_counted_variable_are_joined(robot: Robot, mission: Mission):
    aggregation = entity(eql.count(mission)).where(
        mission.assigned_to == robot, mission.assigned_to == variable(Robot, [])
    )
    assert comparison_sentence(robot, aggregation) == (
        "Find a Robot whose battery is equal to the number of Missions "
        "that is assigned to the Robot and that is assigned to a Robot"
    )


def test_two_relations_of_a_nested_query_are_joined(robot: Robot, mission: Mission):
    other_mission = variable(Mission, [])
    assigned_twice = entity(mission).where(
        mission.assigned_to == robot, mission.assigned_to == variable(Robot, [])
    )
    sentence = verbalize_expression(
        a(entity(other_mission).where(other_mission == a(assigned_twice)))
    )
    assert sentence == (
        "Find a Mission such that the Mission is another Mission "
        "that is assigned to a Robot and that is assigned to a Robot"
    )
