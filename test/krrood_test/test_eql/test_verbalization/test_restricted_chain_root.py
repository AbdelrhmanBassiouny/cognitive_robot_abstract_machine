"""
Tests for the sentence of an attribute of a query: it says the condition of that query.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.factories import (
    a,
    an,
    entity,
    inference,
    not_,
    set_of,
    the,
    variable,
)
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.verbalization._example_domain import (
    Drawer,
    FixedConnection,
    Mission,
    Robot,
)
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

# %% fixtures


@pytest.fixture
def charged_robot() -> Query:
    """
    :return: A query whose attributes the tests read.
    """
    robot = variable(Robot, [])
    return an(entity(robot).where(robot.battery > 50))


# %% the attribute on its own


def test_attribute_of_a_restricted_query(charged_robot: Query):
    assert verbalize_expression(charged_robot.name) == (
        "the name of a Robot whose battery is greater than 50"
    )


def test_attribute_of_a_unique_restricted_query():
    robot = variable(Robot, [])
    unique_robot = the(entity(robot).where(robot.battery > 50))
    assert verbalize_expression(unique_robot.name) == (
        "the name of the unique Robot whose battery is greater than 50"
    )


def test_chained_attribute_of_a_restricted_query():
    mission = variable(Mission, [])
    urgent_mission = an(entity(mission).where(mission.priority > 3))
    assert verbalize_expression(urgent_mission.assigned_to.name) == (
        "the name of the Robot to which a Mission whose priority is greater than 3 "
        "is assigned"
    )


def test_boolean_attribute_of_a_restricted_query(charged_robot: Query):
    assert verbalize_expression(not_(charged_robot.operational)) == (
        "a Robot whose battery is greater than 50 is not operational"
    )


# %% the attribute inside another query


def test_selected_attribute_of_a_restricted_query(charged_robot: Query):
    assert verbalize_expression(a(entity(charged_robot.name))) == (
        "Find the name of a Robot whose battery is greater than 50"
    )


def test_condition_is_said_once_and_kept_apart_from_the_outer_one(
    charged_robot: Query,
):
    query = a(
        set_of(charged_robot.name, charged_robot.battery).where(
            charged_robot.name == "Ada"
        )
    )
    assert verbalize_expression(query) == (
        "Find the name and battery of a Robot whose battery is greater than 50 "
        "such that the name of the Robot is 'Ada'"
    )


def test_attribute_of_a_restricted_query_inside_a_condition(charged_robot: Query):
    other_robot = variable(Robot, [])
    query = a(entity(other_robot).where(other_robot.name == charged_robot.name))
    assert verbalize_expression(query) == (
        "Find a Robot whose name is the name of another Robot whose battery "
        "is greater than 50"
    )


# %% the attribute as the value of an instantiated variable


def test_instantiated_variable_says_the_condition_after_its_fields():
    connection = variable(FixedConnection, [])
    handle_connection = an(entity(connection).where(connection.child.name == "handle"))
    drawer = inference(Drawer)(container=handle_connection.parent)
    assert verbalize_expression(drawer) == (
        "a Drawer, where the container of the Drawer is the parent of a "
        "FixedConnection, such that the name of the child of the FixedConnection "
        "is 'handle'"
    )
