"""
Tests of the conditions stated inside an ``exists`` in queries translated into SQL.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from sqlalchemy import Exists, Select
from sqlalchemy.sql import visitors
from typing_extensions import Any

from krrood.entity_query_language import factories as eql
from krrood.entity_query_language.factories import (
    an,
    and_,
    entity,
    exists,
    for_all,
    not_,
    or_,
    variable,
)
from krrood.entity_query_language.query.query import Query
from krrood.ormatic.data_access_objects.dao import DataAccessObject
from krrood.ormatic.data_access_objects.helper import to_data_access_object
from krrood.ormatic.data_access_objects.to_dao import ToDataAccessObjectState
from krrood.ormatic.eql_interface import UnsupportedQueryTypeError, eql_to_sql
from ..dataset.example_classes import (
    Backreference,
    KRROODOrientation,
    KRROODPipeOptionalOrientation,
    KRROODPose,
    KRROODPosition,
    NestedAction,
    Reference,
)
from ..dataset.semantic_world_like_classes import Body, Drawer

# %% conditions with a translation


@pytest.mark.parametrize(
    "condition",
    [
        lambda body, position, orientation: exists(
            position,
            and_(
                position.x == body.size,
                exists(orientation, orientation.x == position.y),
            ),
        ),
        lambda body, position, orientation: exists(
            position,
            exists(
                orientation,
                and_(position.x == body.size, orientation.x == position.y),
            ),
        ),
        lambda body, position, orientation: exists(
            position, exists(orientation, orientation.x == body.size)
        ),
        lambda body, position, orientation: exists(
            position,
            or_(
                position.x == body.size,
                exists(orientation, orientation.x == body.size),
            ),
        ),
        lambda body, position, orientation: exists(
            position,
            and_(
                position.x == body.size,
                not_(exists(orientation, orientation.x == position.y)),
            ),
        ),
        lambda body, position, orientation: not_(
            exists(position, exists(orientation, orientation.x == body.size))
        ),
        lambda body, position, orientation: exists(position, True),
        lambda body, position, orientation: exists(position, False),
        lambda body, position, orientation: exists(
            position, or_(position.x == body.size, False)
        ),
    ],
)
def test_condition_inside_an_exists_selects_as_in_python(session, database, condition):
    """
    An ``exists`` or a constant inside an ``exists`` selects the same bodies from the
    database as from domains of the same objects.
    """
    bodies = [Body(name=f"Body{size}", size=size) for size in (1, 2, 3)]
    positions = [KRROODPosition(x=x, y=x + 1.0, z=0.0) for x in (1.0, 2.0)]
    orientations = [KRROODOrientation(x=3.0, y=0.0, z=0.0, w=1.0)]
    session.add_all(
        [
            to_data_access_object(source_object=stored_object)
            for stored_object in bodies + positions + orientations
        ]
    )
    session.commit()

    body = variable(type_=Body, domain=bodies)
    from_python = an(
        entity(body).where(
            condition(
                body,
                variable(type_=KRROODPosition, domain=positions),
                variable(type_=KRROODOrientation, domain=orientations),
            )
        )
    ).evaluate()
    stored_body = variable(type_=Body, domain=[])
    from_database = eql_to_sql(
        an(
            entity(stored_body).where(
                condition(
                    stored_body,
                    variable(type_=KRROODPosition, domain=[]),
                    variable(type_=KRROODOrientation, domain=[]),
                )
            )
        ),
        session,
    ).evaluate()

    assert [row.name for row in from_database] == [row.name for row in from_python]


# %% conditions that follow a relationship


@pytest.fixture
def pipes_and_bodies(session, database) -> dict[type, list]:
    """
    :return: The stored objects of either class, by their class: pipes with a position
        at 1 and at 2 and one without a position, bodies of size 1 and 3, and an
        orientation.
    """
    objects = {
        KRROODPipeOptionalOrientation: [
            KRROODPipeOptionalOrientation(x=x, y=0.0, z=0.0, w=None, position=position)
            for x, position in [
                (1.0, KRROODPosition(x=1.0, y=3.0, z=0.0)),
                (2.0, KRROODPosition(x=2.0, y=3.0, z=0.0)),
                (3.0, None),
            ]
        ],
        Body: [Body(name=f"Body{size}", size=size) for size in (1, 3)],
        KRROODOrientation: [KRROODOrientation(x=0.0, y=0.0, z=0.0, w=1.0)],
    }
    session.add_all(
        [
            to_data_access_object(source_object=stored_object)
            for stored_objects in objects.values()
            for stored_object in stored_objects
        ]
    )
    session.commit()
    return objects


@pytest.mark.parametrize(
    "condition",
    [
        lambda body, pipe: exists(pipe, pipe.position.x == body.size),
        lambda body, pipe: not_(exists(pipe, pipe.position.x == body.size)),
        lambda body, pipe: exists(
            pipe, and_(pipe.position.x == 2.0, pipe.position.y == body.size)
        ),
        lambda body, pipe: exists(pipe, not_(pipe.position.x < body.size)),
        lambda body, pipe: exists(
            pipe, and_(pipe.x == 3.0, pipe.position.x != body.size)
        ),
    ],
)
def test_a_relationship_of_the_quantified_variable_selects_as_in_python(
    session, pipes_and_bodies, condition
):
    """
    A condition that follows a relationship of the quantified variable belongs to the
    ``exists``; an object without a related object does not satisfy it.
    """
    bodies = pipes_and_bodies[Body]
    pipes = pipes_and_bodies[KRROODPipeOptionalOrientation]
    body = variable(type_=Body, domain=bodies)
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=pipes)
    from_python = an(entity(body).where(condition(body, pipe))).evaluate()
    body = variable(type_=Body, domain=[])
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=[])
    from_database = eql_to_sql(
        an(entity(body).where(condition(body, pipe))), session
    ).evaluate()

    assert [row.size for row in from_database] == [row.size for row in from_python]


@pytest.mark.parametrize(
    "condition",
    [
        lambda pipe, body: exists(body, pipe.position.x == body.size),
        lambda pipe, body: exists(body, pipe.position.y == body.size),
        lambda pipe, body: not_(exists(body, pipe.position.x == body.size)),
        lambda pipe, body: and_(
            pipe.position.y == 3.0, exists(body, pipe.position.x == body.size)
        ),
        lambda pipe, body: exists(
            body, or_(pipe.x == body.size, pipe.position.x == body.size)
        ),
    ],
)
def test_a_relationship_of_an_outer_variable_selects_as_in_python(
    session, pipes_and_bodies, condition
):
    """
    A condition inside an ``exists`` can follow a relationship of a variable of the
    outer query, which keeps the objects without a related object.
    """
    bodies = pipes_and_bodies[Body]
    pipes = pipes_and_bodies[KRROODPipeOptionalOrientation]
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=pipes)
    body = variable(type_=Body, domain=bodies)
    from_python = an(entity(pipe).where(condition(pipe, body))).evaluate()
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=[])
    body = variable(type_=Body, domain=[])
    from_database = eql_to_sql(
        an(entity(pipe).where(condition(pipe, body))), session
    ).evaluate()

    assert [row.x for row in from_database] == [row.x for row in from_python]


@pytest.mark.parametrize(
    "condition",
    [
        pytest.param(
            lambda body, pipe, position, orientation: exists(
                position, and_(position.x == 2.0, pipe.position.x == body.size)
            ),
            id="in_a_conjunction",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: exists(
                position, or_(position.x == body.size, pipe.position.y == body.size)
            ),
            id="in_an_or",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: exists(
                position, and_(position.x == 2.0, not_(pipe.position.y != body.size))
            ),
            id="negated",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: exists(
                orientation,
                and_(
                    exists(pipe, and_(pipe.position == position, pipe.x == 1.0)),
                    exists(
                        pipe,
                        and_(pipe.position == position, position.x != body.size),
                    ),
                ),
            ),
            id="in_two_nested_exists",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: or_(
                exists(position, pipe.position.x == body.size),
                exists(position, and_(position.x == 2.0, pipe.position.y == body.size)),
            ),
            id="in_either_of_two_exists",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: and_(
                exists(position, and_(pipe.position == position, position.x == 1.0)),
                exists(orientation, pipe.position.x != body.size),
            ),
            id="in_both_of_two_exists",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: and_(
                exists(position, and_(pipe.position == position, position.x == 1.0)),
                exists(
                    orientation,
                    or_(pipe.position.x != body.size, orientation.x == 1.0),
                ),
            ),
            id="in_an_or_of_the_second_exists",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: and_(
                not_(exists(position, pipe.position == position)),
                exists(orientation, pipe.x == body.size),
            ),
            id="in_a_negated_one_of_two_exists",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: and_(
                pipe.x == 1.0, exists(orientation, pipe.position.x != body.size)
            ),
            id="next_to_the_exists_too",
        ),
    ],
)
def test_a_relationship_of_a_variable_that_is_not_selected_selects_as_in_python(
    session, pipes_and_bodies, condition
):
    """
    A comparison can follow a relationship of a variable that is neither selected nor
    the one of the ``exists``.

    It ranges over every object of its class, and the conditions that share it have to
    hold for the same object.
    """

    def query(
        *, bodies: list, pipes: list, positions: list, orientations: list
    ) -> Query:
        body = variable(type_=Body, domain=bodies)
        pipe = variable(type_=KRROODPipeOptionalOrientation, domain=pipes)
        position = variable(type_=KRROODPosition, domain=positions)
        orientation = variable(type_=KRROODOrientation, domain=orientations)
        return an(entity(body).where(condition(body, pipe, position, orientation)))

    pipes = pipes_and_bodies[KRROODPipeOptionalOrientation]
    from_python = query(
        bodies=pipes_and_bodies[Body],
        pipes=pipes,
        positions=[pipe.position for pipe in pipes if pipe.position is not None],
        orientations=pipes_and_bodies[KRROODOrientation],
    ).evaluate()
    from_database = eql_to_sql(
        query(bodies=[], pipes=[], positions=[], orientations=[]), session
    ).evaluate()

    assert {row.size for row in from_database} == {row.size for row in from_python}


@pytest.mark.parametrize(
    "condition",
    [
        pytest.param(
            lambda body, pipe, position, orientation: and_(
                exists(position, position.x <= pipe.x),
                exists(orientation, pipe.x == body.size),
            ),
            id="in_two_exists",
        ),
        pytest.param(
            lambda body, pipe, position, orientation: exists(
                position, and_(position.x <= pipe.x, pipe.x == body.size)
            ),
            id="in_one_exists",
        ),
    ],
)
@pytest.mark.parametrize(
    ("clauses", "expected_sizes"),
    [
        pytest.param(
            lambda query, body, pipe: query.ordered_by(
                variable=pipe.x, descending=True
            ),
            [3, 1],
            id="ordering",
        ),
        pytest.param(
            lambda query, body, pipe: query.grouped_by(body.size).having(
                eql.min(pipe.x) > 1.0
            ),
            [3],
            id="having",
        ),
        pytest.param(
            lambda query, body, pipe: query.grouped_by(pipe.x).having(
                eql.min(body.size) > 1
            ),
            [3],
            id="grouping",
        ),
    ],
)
def test_clauses_after_the_condition_read_the_same_object_as_an_exists(
    session, pipes_and_bodies, condition, clauses, expected_sizes
):
    """
    An ordering, a grouping or a ``HAVING`` on a variable that is not selected reads the
    object that satisfies the conditions inside the ``exists``.
    """
    body = variable(type_=Body, domain=[])
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=[])
    position = variable(type_=KRROODPosition, domain=[])
    orientation = variable(type_=KRROODOrientation, domain=[])
    query = entity(body).where(condition(body, pipe, position, orientation))

    rows = eql_to_sql(an(clauses(query, body, pipe)), session).evaluate()

    assert [row.size for row in rows] == expected_sizes


def test_a_comparison_that_has_to_hold_takes_no_subquery_of_its_own(session):
    """
    The joins of a comparison that has to hold are part of the ``exists``, so that the
    database can plan them together.
    """
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=[])
    body = variable(type_=Body, domain=[])
    condition = and_(pipe.position.x == body.size, body.size > 1)
    query = an(entity(pipe).where(exists(body, condition)))

    statement = eql_to_sql(query, session).sql_query

    subqueries = [
        element
        for element in visitors.iterate(statement.whereclause)
        if isinstance(element, Select)
    ]
    assert len(subqueries) == 1


def test_each_side_of_an_or_becomes_an_exists_of_its_own(session):
    """
    An ``or_`` that is the whole condition of an ``exists`` is one ``exists`` for each
    side, so that the database can plan the joins of each side.
    """
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=[])
    body = variable(type_=Body, domain=[])
    condition = or_(pipe.position.x == body.size, or_(pipe.x == 1.0, body.size > 1))
    query = an(entity(pipe).where(exists(body, condition)))

    statement = eql_to_sql(query, session).sql_query

    elements = list(visitors.iterate(statement.whereclause))
    assert len([element for element in elements if isinstance(element, Exists)]) == 3
    assert len([element for element in elements if isinstance(element, Select)]) == 3


# %% paths of several relationships


@dataclass(kw_only=True)
class StoredObject:
    """
    An object and its row in the database.
    """

    domain_object: Any
    """
    The object as Python holds it.
    """

    row: DataAccessObject
    """
    The object as the database holds it.
    """


@pytest.fixture
def objects_with_paths(session, database) -> dict[type, list[StoredObject]]:
    """
    :return: The stored objects by their class: a chain of three references linked by
        two back references, and three poses with one action for each of the first two
        and one action without a pose.
    """
    references = [Reference(value=3)]
    backreferences = []
    for value in (2, 1):
        backreferences.append(
            Backreference(unmappable={value: value}, reference=references[-1])
        )
        references.append(Reference(value=value, backreference=backreferences[-1]))
    poses = [
        KRROODPose(
            position=KRROODPosition(x=x, y=0.0, z=0.0),
            orientation=KRROODOrientation(x=x, y=0.0, z=0.0, w=1.0),
        )
        for x in (1.0, 2.0, 3.0)
    ]
    body = Body(name="Body")
    objects = {
        Reference: references,
        Backreference: backreferences,
        KRROODPose: poses,
        KRROODPosition: [pose.position for pose in poses],
        NestedAction: [
            NestedAction(obj=body, pose=pose) for pose in [*poses[:2], None]
        ],
    }
    state = ToDataAccessObjectState()
    stored_objects = {
        stored_type: [
            StoredObject(
                domain_object=domain_object,
                row=to_data_access_object(source_object=domain_object, state=state),
            )
            for domain_object in domain_objects
        ]
        for stored_type, domain_objects in objects.items()
    }
    session.add_all(
        [stored.row for of_type in stored_objects.values() for stored in of_type]
    )
    session.commit()
    return stored_objects


@pytest.mark.parametrize(
    "selected_type, quantified_type, condition",
    [
        pytest.param(
            NestedAction,
            KRROODPosition,
            lambda action, position: action.pose.position == position,
            id="two_steps_to_a_variable",
        ),
        pytest.param(
            KRROODPosition,
            NestedAction,
            lambda position, action: action.pose.position == position,
            id="two_steps_from_the_quantified_variable",
        ),
        pytest.param(
            Reference,
            Backreference,
            lambda reference, backreference: (
                reference.backreference.reference.backreference == backreference
            ),
            id="three_steps_to_a_variable",
        ),
        pytest.param(
            Backreference,
            Reference,
            lambda backreference, reference: (
                reference.backreference.reference.backreference == backreference
            ),
            id="three_steps_from_the_quantified_variable",
        ),
        pytest.param(
            NestedAction,
            KRROODPose,
            lambda action, pose: action.pose.position == pose.position,
            id="two_steps_to_a_relationship",
        ),
        pytest.param(
            Reference,
            Backreference,
            lambda reference, backreference: (
                reference.backreference.reference == backreference.reference
            ),
            id="two_steps_to_a_relationship_of_another_class",
        ),
    ],
)
@pytest.mark.parametrize(
    "combination",
    [
        pytest.param(lambda compared: compared, id="alone"),
        pytest.param(lambda compared: and_(compared, compared), id="twice"),
        pytest.param(lambda compared: or_(compared, False), id="in_or"),
        pytest.param(
            lambda compared: and_(or_(compared, False), True),
            id="in_or_of_a_conjunction",
        ),
        pytest.param(lambda compared: not_(not_(compared)), id="negated_twice"),
    ],
)
def test_a_path_to_a_related_object_selects_as_in_python(
    objects_with_paths, session, selected_type, quantified_type, condition, combination
):
    """
    A path of several relationships inside an ``exists`` can be compared with a variable
    or with another relationship, wherever in the condition the comparison stands.
    """
    selected_objects = objects_with_paths[selected_type]

    def query(*, selected_domain: list, quantified_domain: list) -> Query:
        selected = variable(type_=selected_type, domain=selected_domain)
        quantified = variable(type_=quantified_type, domain=quantified_domain)
        compared = combination(condition(selected, quantified))
        return an(entity(selected).where(exists(quantified, compared)))

    from_python = query(
        selected_domain=[stored.domain_object for stored in selected_objects],
        quantified_domain=[
            stored.domain_object for stored in objects_with_paths[quantified_type]
        ],
    ).evaluate()
    found = {id(domain_object) for domain_object in from_python}
    from_database = eql_to_sql(
        query(selected_domain=[], quantified_domain=[]), session
    ).evaluate()

    expected = {
        stored.row.database_id
        for stored in selected_objects
        if id(stored.domain_object) in found
    }
    assert 0 < len(expected) < len(selected_objects)
    assert {row.database_id for row in from_database} == expected


# %% conditions without a translation


@pytest.mark.parametrize(
    "condition",
    [
        lambda drawer, position: drawer.correct,
        lambda drawer, position: for_all(position, position.x == 1.0),
        lambda drawer, position: and_(drawer.correct, drawer.correct == True),
    ],
)
def test_condition_without_a_translation_inside_an_exists_raises(session, condition):
    """
    A condition that cannot be translated inside an ``exists`` is refused, since the
    query would select too many objects without it.
    """
    body = variable(type_=Body, domain=[])
    drawer = variable(type_=Drawer, domain=[])
    position = variable(type_=KRROODPosition, domain=[])
    query = an(entity(body).where(exists(drawer, condition(drawer, position))))

    with pytest.raises(UnsupportedQueryTypeError):
        eql_to_sql(query, session)
