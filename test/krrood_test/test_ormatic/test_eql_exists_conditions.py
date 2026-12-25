"""
Tests of the conditions stated inside an ``exists`` in queries translated into SQL.
"""

from __future__ import annotations

import pytest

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
from krrood.ormatic.data_access_objects.helper import to_data_access_object
from krrood.ormatic.eql_interface import UnsupportedQueryTypeError, eql_to_sql
from ..dataset.example_classes import (
    KRROODOrientation,
    KRROODPipeOptionalOrientation,
    KRROODPosition,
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
        at 1 and at 2 and one without a position, and bodies of size 1 and 3.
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


def test_a_relationship_of_a_variable_no_query_reads_raises(session):
    """
    A relationship of a variable that occurs in the ``exists`` only, but is not the
    quantified one, is refused, since no enclosing query reads a row to follow it from.
    """
    body = variable(type_=Body, domain=[])
    position = variable(type_=KRROODPosition, domain=[])
    pipe = variable(type_=KRROODPipeOptionalOrientation, domain=[])
    query = an(entity(body).where(exists(position, pipe.position.x == body.size)))

    with pytest.raises(UnsupportedQueryTypeError):
        eql_to_sql(query, session)
