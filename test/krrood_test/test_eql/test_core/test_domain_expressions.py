"""
Tests for matches and variables whose domain is an expression: they range, for each
binding of the expression, over the elements of the value it evaluates to.
"""

from __future__ import annotations

import itertools
import operator
from dataclasses import dataclass

import pytest

from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.factories import (
    a,
    an,
    count,
    entity,
    exists,
    flat_variable,
    for_all,
    or_,
    set_of,
    variable,
    variable_from,
)
from krrood.entity_query_language.query.query import Entity, SetOf

from ...dataset.semantic_world_like_classes import (
    Body,
    Container,
    Connection,
    FixedConnection,
    Handle,
    PrismaticConnection,
    World,
)
from ...dataset.journeys import Journey, Route, Stop

# %% fixtures


@dataclass(kw_only=True)
class TwoWorlds:
    """
    Two worlds, each with one fixed and one prismatic connection of its own.
    """

    first: World
    """
    The first world.
    """

    second: World
    """
    The second world.
    """

    @property
    def worlds(self) -> list[World]:
        """
        :return: Both worlds, the first one first.
        """
        return [self.first, self.second]


def world_with_connections(identifier: int) -> World:
    """
    :param identifier: The identifier of the world.
    :return: A world with a fixed and a prismatic connection between a container and a
        handle.
    """
    container = Container(name=f"container {identifier}")
    handle = Handle(name=f"handle {identifier}")
    return World(
        id=identifier,
        bodies=[container, handle],
        connections=[
            FixedConnection(parent=container, child=handle),
            PrismaticConnection(parent=container, child=handle),
        ],
    )


@pytest.fixture
def two_worlds() -> TwoWorlds:
    """
    :return: Two fresh worlds for each test.
    """
    return TwoWorlds(first=world_with_connections(1), second=world_with_connections(2))


# %% typed domains


def test_match_ranges_over_the_elements_of_its_domain_expression(two_worlds):
    """
    A match whose domain is an expression takes each element of the expression's value,
    for each binding of the expression, in that order.
    """
    world = variable(World, two_worlds.worlds)

    result = a(Connection).from_(domain=world.connections).tolist()

    assert result == [*two_worlds.first.connections, *two_worlds.second.connections]


def test_match_keeps_only_the_elements_of_its_type(two_worlds):
    """
    Elements of the domain expression that are not instances of the match's type are
    left out.
    """
    world = variable(World, two_worlds.worlds)

    result = a(FixedConnection).from_(domain=world.connections).tolist()

    assert result == [
        two_worlds.first.connections[0],
        two_worlds.second.connections[0],
    ]


def test_each_element_is_bound_with_the_binding_it_came_from(two_worlds):
    """
    Selected together with the variable its domain is read from, a match pairs each
    value of that variable with its own elements only.
    """
    world = variable(World, two_worlds.worlds)
    connection = a(FixedConnection).from_(domain=world.connections)

    result = set_of(world, connection).tolist()

    assert [(row[world], row[connection]) for row in result] == [
        (two_worlds.first, two_worlds.first.connections[0]),
        (two_worlds.second, two_worlds.second.connections[0]),
    ]


def test_match_selected_before_its_domain_binds_the_domain_expression(two_worlds):
    """
    The pairing holds when the match is selected before the variable its domain is read
    from.
    """
    world = variable(World, two_worlds.worlds)
    connection = a(FixedConnection).from_(domain=world.connections)

    result = set_of(connection, world).tolist()

    assert [(row[world], row[connection]) for row in result] == [
        (two_worlds.first, two_worlds.first.connections[0]),
        (two_worlds.second, two_worlds.second.connections[0]),
    ]


def test_domain_expression_can_be_filtered_by_its_elements(two_worlds):
    """
    A condition on the match's values filters the elements of its domain expression.
    """
    world = variable(World, two_worlds.worlds)
    body = a(Body).from_(domain=world.bodies)

    result = body.where(body.name == "handle 2").tolist()

    assert result == [two_worlds.second.bodies[1]]


def test_match_with_a_pattern_ranges_over_its_domain_expression(two_worlds):
    """
    A domain expression given after a pattern call ranges the match over its elements
    and keeps the pattern.
    """
    world = variable(World, two_worlds.worlds)

    result = a(Body)(name="handle 2").from_(domain=world.bodies).tolist()

    assert result == [two_worlds.second.bodies[1]]


def test_where_condition_before_a_domain_expression_constrains_the_match(
    two_worlds,
):
    """
    A condition recorded before the domain expression is given still constrains the
    match.
    """
    world = variable(World, two_worlds.worlds)
    body = a(Body)
    body.where(body.name == "handle 2")

    result = body.from_(domain=world.bodies).tolist()

    assert result == [two_worlds.second.bodies[1]]


# %% untyped domains


def test_variable_from_an_expression_ranges_over_its_elements(two_worlds):
    """
    An untyped variable over an expression takes each element of the expression's value.
    """
    world = variable(World, two_worlds.worlds)

    result = variable_from(world.bodies).tolist()

    assert result == [*two_worlds.first.bodies, *two_worlds.second.bodies]


def test_flattening_keeps_values_that_are_not_collections(two_worlds):
    """
    A value declared as one object, such as a string, is its only element rather than
    being iterated.
    """
    body = variable(Body, two_worlds.first.bodies)

    result = flat_variable(body.name).tolist()

    assert result == [live_body.name for live_body in two_worlds.first.bodies]


def test_variable_from_an_expression_is_a_variable_over_it(two_worlds):
    """
    An untyped variable over an expression is a variable, like a typed one.
    """
    world = variable(World, two_worlds.worlds)

    assert isinstance(variable_from(world.bodies), Variable)


def test_flat_variable_is_deprecated_for_variable_from(two_worlds):
    """
    Flattening warns that it is deprecated and gives what :func:`variable_from` gives.
    """
    world = variable(World, two_worlds.worlds)

    with pytest.deprecated_call():
        bodies = flat_variable(world.bodies)

    assert bodies.tolist() == variable_from(world.bodies).tolist()


def test_attribute_through_an_untyped_domain_reads_the_element_type(two_worlds):
    """
    An attribute of an untyped variable over a collection is read on its elements.
    """
    world = variable(World, two_worlds.worlds)

    result = variable_from(world.bodies).name.tolist()

    assert result == [
        body.name for world_ in two_worlds.worlds for body in world_.bodies
    ]


# %% values that are absent or not collections


@dataclass(kw_only=True)
class Journeys:
    """
    Journeys that cover a missing collection, an iterable single object and a value of
    undeclared type.
    """

    harbour: Stop
    """
    A stop of the route.
    """

    tower: Stop
    """
    A stop added to the route.
    """

    planned: Journey
    """
    A journey with an extra stop.
    """

    unplanned: Journey
    """
    A journey whose extra stops are ``None``.
    """

    @property
    def journeys(self) -> list[Journey]:
        """
        :return: Both journeys, the planned one first.
        """
        return [self.planned, self.unplanned]


@pytest.fixture
def journeys() -> Journeys:
    """
    :return: Two journeys along one route of one stop.
    """
    harbour, tower = Stop(name="harbour"), Stop(name="tower")
    route = Route(stops=[harbour])
    return Journeys(
        harbour=harbour,
        tower=tower,
        planned=Journey(name="planned", route=route, extra_stops=[tower]),
        unplanned=Journey(name="unplanned", route=route),
    )


def test_absent_collection_has_no_elements(journeys):
    """
    A collection that is ``None`` gives no element and drops the binding it came from.
    """
    journey = variable(Journey, journeys.journeys)
    extra_stop = variable_from(journey.extra_stops)

    result = set_of(journey, extra_stop).tolist()

    assert [(row[journey], row[extra_stop]) for row in result] == [
        (journeys.planned, journeys.tower)
    ]


def test_iterable_object_declared_as_one_value_is_its_only_element(journeys):
    """
    An object declared as one value is not iterated, even when its class can be.
    """
    journey = variable(Journey, journeys.journeys)

    result = variable_from(journey.route).tolist()

    assert result == [journeys.planned.route, journeys.unplanned.route]


def test_value_of_undeclared_type_is_read_as_its_runtime_kind(journeys):
    """
    A value whose kind is not declared gives its elements when it is a collection.
    """
    journey = variable(Journey, [journeys.planned])

    result = variable_from(journey.every_stop()).tolist()

    assert result == journeys.planned.every_stop()


# %% quantifiers over a match


def test_existential_quantifier_over_a_match_ranges_over_its_domain(journeys):
    """
    Some extra stop of a journey is the tower, for the journey whose stops are its own.
    """
    journey = a(Journey).from_(domain=journeys.journeys)
    stop = a(Stop).from_(domain=journey.extra_stops)

    result = journey.where(exists(stop, stop.name == journeys.tower.name)).tolist()

    assert result == [journeys.planned]


def test_universal_quantifier_over_a_match_ranges_over_its_domain(journeys):
    """
    Every extra stop of a journey is the harbour, vacuously so for a journey without
    extra stops.
    """
    journey = a(Journey).from_(domain=journeys.journeys)
    stop = a(Stop).from_(domain=journey.extra_stops)

    result = journey.where(for_all(stop, stop.name == journeys.harbour.name)).tolist()

    assert result == [journeys.unplanned]


def test_quantifier_over_a_match_states_its_pattern(journeys):
    """
    A quantifier over a match with a pattern states the pattern of each value.
    """
    journey = a(Journey).from_(domain=journeys.journeys)
    tower = a(Stop)(name=journeys.tower.name).from_(domain=journey.extra_stops)

    result = journey.where(exists(tower, True)).tolist()

    assert result == [journeys.planned]


# %% queries as domains


@pytest.fixture
def numbers_up_to_three() -> Entity[int]:
    """
    :return: A query for the numbers 1, 2 and 3.
    """
    number = variable(int, [1, 2, 3, 4])
    return an(entity(number).where(number < 4))


@pytest.mark.parametrize(
    "ranging_over",
    [
        pytest.param(lambda query: variable(int, domain=query), id="variable"),
        pytest.param(variable_from, id="untyped_variable"),
        pytest.param(lambda query: a(int).from_(domain=query), id="match"),
    ],
)
def test_variables_over_one_query_range_independently(
    ranging_over, numbers_up_to_three
):
    """
    Two variables over the same query take every pair of its rows, as they do over the
    same list, so that a condition can relate one row to another.
    """
    smaller = ranging_over(numbers_up_to_three)
    larger = ranging_over(numbers_up_to_three)

    pairs = set_of(smaller, larger).where(smaller < larger).tolist()

    assert [(pair[smaller], pair[larger]) for pair in pairs] == [(1, 2), (1, 3), (2, 3)]


def test_variable_over_a_query_takes_one_value_wherever_it_is_used(numbers_up_to_three):
    """
    Every use of one variable over a query refers to the same row of the query.
    """
    number = variable(int, domain=numbers_up_to_three)

    assert entity(number).where(number > 1, number < 3).tolist() == [2]


def test_variable_over_a_query_is_independent_of_the_query_as_an_operand(
    numbers_up_to_three,
):
    """
    A query compared with stands for one of its rows, whichever row a variable over the
    query takes.
    """
    number = variable(int, domain=numbers_up_to_three)

    pairs = (
        set_of(number, numbers_up_to_three).where(number < numbers_up_to_three).tolist()
    )

    assert [(pair[number], pair[numbers_up_to_three]) for pair in pairs] == [
        (1, 2),
        (1, 3),
        (2, 3),
    ]


def test_quantified_variable_ranges_over_all_rows_of_a_query_another_variable_uses(
    numbers_up_to_three,
):
    """
    A quantifier over the rows of a query looks at all of them for each value of a
    variable over the same query, which it keeps at most once.
    """
    number = variable(int, domain=numbers_up_to_three)
    other = variable(int, domain=numbers_up_to_three)

    assert entity(number).where(exists(other, other > number)).tolist() == [1, 2]
    assert entity(number).where(for_all(other, other <= number)).tolist() == [3]


@pytest.mark.parametrize(
    "ranging_over",
    [
        pytest.param(lambda query: variable(int, domain=query), id="same_query"),
        pytest.param(lambda query: variable(int, [1, 2, 3]), id="list"),
    ],
)
def test_quantified_query_is_compared_with_the_row_around_it(
    ranging_over, numbers_up_to_three
):
    """
    A quantifier over a query itself looks at all of its rows for each value of a
    variable outside of it, which it keeps at most once.
    """
    number = ranging_over(numbers_up_to_three)

    all_are_at_least_the_number = for_all(
        numbers_up_to_three, numbers_up_to_three >= number
    )
    number_is_more_than_one = for_all(numbers_up_to_three, number > 1)

    assert entity(number).where(all_are_at_least_the_number).tolist() == [1]
    assert entity(number).where(number_is_more_than_one).tolist() == [2, 3]


def test_query_as_an_operand_keeps_the_row_around_it(numbers_up_to_three):
    """
    A row found through a query compared with in one condition still fulfils the other
    conditions.
    """
    number = variable(int, [1, 2, 3])
    larger = variable(int, [1, 2, 3])

    rows = (
        set_of(number, larger, numbers_up_to_three)
        .where(or_(number == 1, numbers_up_to_three == 3), larger > number)
        .tolist()
    )

    assert {(row[number], row[larger], row[numbers_up_to_three]) for row in rows} == {
        (number, larger, row)
        for number, larger, row in itertools.product([1, 2, 3], repeat=3)
        if (number == 1 or row == 3) and larger > number
    }


def test_quantifier_correlates_through_a_match_as_a_domain(two_worlds):
    """
    A quantified variable over a match takes the object the match stands for in the row
    around it, since a match is part of the query it is used in.
    """
    world = variable(World, two_worlds.worlds)
    connection = a(Connection).from_(domain=world.connections)
    read_connection = variable(Connection, domain=connection)
    wanted = two_worlds.first.connections[0]

    worlds = entity(world).where(exists(read_connection, read_connection == wanted))

    assert worlds.tolist() == [two_worlds.first]


def test_rows_of_a_query_are_counted_for_each_row_of_the_same_query(
    numbers_up_to_three,
):
    """
    Grouping by one variable over a query aggregates over all the rows another variable
    over it takes.
    """
    number = variable(int, domain=numbers_up_to_three)
    other = variable(int, domain=numbers_up_to_three)
    number_of_others = count(other)

    counts = (
        set_of(number, number_of_others)
        .where(other >= number)
        .grouped_by(number)
        .tolist()
    )

    assert {row[number]: row[number_of_others] for row in counts} == {1: 3, 2: 2, 3: 1}


def test_variables_over_one_match_share_the_matched_object(two_worlds):
    """
    A match is part of the query it is used in, so it stands for one object per row,
    also when several variables read their values from it.
    """
    world = variable(World, two_worlds.worlds)
    connection = a(Connection).from_(domain=world.connections)
    first, second = variable_from(connection), variable_from(connection)

    rows = set_of(first, second).tolist()

    assert [(row[first], row[second]) for row in rows] == [
        (each, each)
        for each in [*two_worlds.first.connections, *two_worlds.second.connections]
    ]


# %% queries for several values as domains


@pytest.fixture
def number_and_letter_rows() -> SetOf:
    """
    A query for two values, whose rows are every number with every letter.
    """
    return set_of(variable(int, domain=[1, 2]), variable(str, domain=["x", "y"]))


def test_variable_over_a_query_for_several_values_takes_whole_rows(
    number_and_letter_rows,
):
    number, letter = number_and_letter_rows._selected_variables_
    row = variable_from(number_and_letter_rows)
    assert [(taken[number], taken[letter]) for taken in row.tolist()] == [
        (1, "x"),
        (1, "y"),
        (2, "x"),
        (2, "y"),
    ]


def test_variable_over_rows_reads_the_values_of_one_row(number_and_letter_rows):
    number, letter = number_and_letter_rows._selected_variables_
    row = variable_from(number_and_letter_rows)
    query = set_of(row[number], row[letter]).where(row[number] == 2)
    assert [tuple(answer.values()) for answer in query.tolist()] == [
        (2, "x"),
        (2, "y"),
    ]


def test_rows_stay_whole_through_a_query_over_them(number_and_letter_rows):
    row = variable_from(number_and_letter_rows)
    assert variable_from(entity(row)).tolist() == number_and_letter_rows.tolist()


def test_quantified_row_is_related_to_the_row_around_it(number_and_letter_rows):
    number, letter = number_and_letter_rows._selected_variables_
    candidate = variable(int, domain=[1, 2, 3])
    row = variable_from(number_and_letter_rows)
    query = entity(candidate).where(exists(row, row[number] == candidate))
    assert query.tolist() == [1, 2]


@pytest.mark.parametrize(
    "comparison, expected_pairs", [(operator.eq, 4), (operator.ne, 12)]
)
def test_rows_are_compared_by_the_values_they_hold(
    number_and_letter_rows, comparison, expected_pairs
):
    """
    Every row binds the same expressions, so comparing only those made all rows equal.
    """
    first = variable_from(number_and_letter_rows)
    second = variable_from(number_and_letter_rows)
    query = set_of(first, second).where(comparison(first, second))
    assert len(query.tolist()) == expected_pairs


def test_mappings_are_compared_by_the_values_they_hold():
    mapping = variable_from([{"battery": 1}, {"battery": 2}])
    query = entity(mapping).where(mapping == {"battery": 2})
    assert query.tolist() == [{"battery": 2}]


# %% equal rows are one row


@pytest.fixture
def repeated_rows() -> SetOf:
    """
    A query for one value whose rows are 1, 1 and 2.
    """
    return set_of(variable(int, domain=[1, 1, 2]))


def test_distinct_rows_hold_different_values(repeated_rows):
    [number] = repeated_rows._selected_variables_
    row = variable_from(repeated_rows)
    assert [taken[number] for taken in entity(row).distinct().tolist()] == [1, 2]


def test_distinct_rows_are_counted_once(repeated_rows):
    row = variable_from(repeated_rows)
    assert count(row, distinct=True).tolist() == [2]


def test_equal_rows_form_one_group(repeated_rows):
    row = variable_from(repeated_rows)
    query = entity(count(row)).grouped_by(row)
    assert query.tolist() == [2, 1]
