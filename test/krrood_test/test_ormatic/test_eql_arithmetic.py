"""
Tests of translating arithmetic in entity queries into SQL.
"""

from __future__ import annotations

from collections.abc import Callable
from statistics import mean

import pytest
from sqlalchemy.orm import Session
from typing_extensions import Any

from krrood.entity_query_language.factories import (
    average,
    count,
    entity,
    in_,
    not_,
    or_,
    set_of,
    sum,
    variable,
)
from krrood.entity_query_language.operators.math_operations import MathOperator
from krrood.entity_query_language.query.query import Query
from krrood.ormatic.data_access_objects.helper import to_data_access_object
from krrood.ormatic.eql_interface import (
    NonNumericOperandError,
    SharedTableInArithmeticQueryError,
    UnsupportedMathOperatorError,
    eql_to_sql,
)
from krrood.ormatic.exceptions import NoDAOFoundForSelectionError

from ..dataset.semantic_world_like_classes import Body, FixedConnection, Handle

# %% stored objects


@pytest.fixture
def stored_bodies(session: Session, database: None) -> list[Body]:
    """
    :return: Three bodies of different sizes, which the database holds as well.
    """
    bodies = [
        Body(name="small", size=1),
        Body(name="medium", size=2),
        Body(name="large", size=3),
    ]
    session.add_all([to_data_access_object(source_object=body) for body in bodies])
    session.commit()
    return bodies


# %% the same answers as in Python


@pytest.mark.parametrize(
    "condition",
    [
        lambda body: body.size + 1 == 3,
        lambda body: 3 == 1 + body.size,
        lambda body: 3 - body.size > 0,
        lambda body: -body.size < -1,
        lambda body: (body.size + 1) * 2 - body.size >= 5,
        lambda body: body.size * body.size > body.size + 1,
        lambda body: body.size / 2 == 1.5,
        lambda body: in_(body.size + 1, [2, 4]),
        lambda body: not_(body.size + 1 == 3),
        lambda body: or_(body.size - 1 == 0, body.size * 2 == 6),
    ],
)
def test_a_condition_with_arithmetic_selects_the_same_objects(
    session: Session, stored_bodies: list[Body], condition: Callable[[Any], Any]
) -> None:
    def query(body: Any) -> Query:
        return entity(body).where(condition(body))

    expected = {
        body.name for body in query(variable(Body, domain=stored_bodies)).evaluate()
    }

    selected = eql_to_sql(query(variable(Body, domain=[])), session).evaluate()

    assert expected
    assert {body.name for body in selected} == expected


@pytest.mark.parametrize(
    "selection",
    [
        lambda body: (body.name, body.size + 1),
        lambda body: (body.size * 0.5,),
        lambda body: (body.size / 2, 6 / body.size),
        lambda body: (body.size - body.size, -body.size),
        lambda body: (sum(body.size * 2),),
    ],
)
def test_selected_arithmetic_has_the_same_values_and_types(
    session: Session, stored_bodies: list[Body], selection: Callable[[Any], tuple]
) -> None:
    def rows(query: Any) -> list[list[tuple[type, Any]]]:
        return sorted(
            (
                [(type(value), value) for value in row.values()]
                for row in query.evaluate()
            ),
            key=repr,
        )

    in_python = rows(set_of(*selection(variable(Body, domain=stored_bodies))))
    in_database = rows(
        eql_to_sql(set_of(*selection(variable(Body, domain=[]))), session)
    )

    assert in_python
    assert in_database == in_python


def test_objects_are_ordered_by_arithmetic(
    session: Session, stored_bodies: list[Body]
) -> None:
    body = variable(Body, domain=[])

    ordered = eql_to_sql(entity(body).ordered_by(variable=-body.size), session)

    assert [body.name for body in ordered.evaluate()] == [
        body.name for body in reversed(stored_bodies)
    ]


# %% arithmetic SQL would compute differently


@pytest.mark.parametrize(
    ("condition", "math_operator"),
    [
        (lambda body: body.size // 2 == 1, MathOperator.FLOOR_DIVIDE),
        (lambda body: body.size % 2 == 1, MathOperator.MODULO),
        (lambda body: body.size**2 == 4, MathOperator.POWER),
    ],
)
def test_an_operator_that_sql_computes_differently_is_refused(
    session: Session,
    condition: Callable[[Any], Any],
    math_operator: MathOperator,
) -> None:
    body = variable(Body, domain=[])

    with pytest.raises(UnsupportedMathOperatorError) as error:
        eql_to_sql(entity(body).where(condition(body)), session)

    assert error.value.math_operator is math_operator


def test_the_average_of_numbers_is_a_number(
    session: Session, stored_bodies: list[Body]
) -> None:
    body = variable(Body, domain=[])

    [row] = eql_to_sql(set_of(average(body.size) / 2 + 1), session).evaluate()

    [value] = row.values()
    assert value == mean(body.size for body in stored_bodies) / 2 + 1
    assert type(value) is float


def test_counted_objects_of_no_known_table_are_refused(session: Session) -> None:
    """
    Without a table to count in, the database would count the one empty row it has.
    """
    body = variable(Body, domain=[])

    with pytest.raises(NoDAOFoundForSelectionError):
        eql_to_sql(set_of(count(body) * 2), session)


@pytest.mark.parametrize(
    "operand",
    [
        lambda connection: connection,
        lambda connection: connection.parent,
        lambda connection: connection.parent.name,
        lambda connection: average(connection.parent.name),
        lambda connection: average(connection.parent),
        lambda connection: sum(connection.parent),
    ],
)
def test_arithmetic_on_anything_but_numbers_is_refused(
    session: Session, operand: Callable[[Any], Any]
) -> None:
    connection = variable(FixedConnection, domain=[])

    with pytest.raises(NonNumericOperandError) as error:
        eql_to_sql(set_of(connection.parent.size, operand(connection) * 2), session)

    assert error.value.math_operator is MathOperator.MULTIPLY


def test_arithmetic_with_none_is_refused(session: Session) -> None:
    body = variable(Body, domain=[])

    with pytest.raises(NonNumericOperandError):
        eql_to_sql(set_of(body.size + None), session)


@pytest.mark.parametrize("other_class", [Body, Handle])
@pytest.mark.parametrize(
    "query",
    [
        lambda body, other: entity(body).where(body.size + 1 == other.size),
        lambda body, other: set_of(body.size - other.size),
        lambda body, other: set_of(body.size, other.size).where(body.size + 1 == 2),
        lambda body, other: set_of(body.size, other.size).ordered_by(
            variable=body.size - other.size
        ),
    ],
)
def test_arithmetic_beside_two_variables_of_one_table_is_refused(
    session: Session, other_class: type[Body], query: Callable[[Any, Any], Query]
) -> None:
    body = variable(Body, domain=[])
    other = variable(other_class, domain=[])

    with pytest.raises(SharedTableInArithmeticQueryError) as error:
        eql_to_sql(query(body, other), session)

    assert set(error.value.variables) == {body, other}


def test_arithmetic_on_variables_of_different_tables(
    session: Session, stored_bodies: list[Body]
) -> None:
    """
    An attribute of a related object is read from its own table.
    """
    small, medium, _ = stored_bodies
    connection = FixedConnection(parent=small, child=medium)
    session.add(to_data_access_object(source_object=connection))
    session.commit()

    def rows(query: Any) -> list[tuple]:
        return [tuple(row.values()) for row in query.evaluate()]

    def query(connections: list[FixedConnection]) -> Query:
        connected = variable(FixedConnection, domain=connections)
        return set_of(connected.parent.size + connected.child.size * 10)

    assert rows(eql_to_sql(query([]), session)) == rows(query([connection]))
