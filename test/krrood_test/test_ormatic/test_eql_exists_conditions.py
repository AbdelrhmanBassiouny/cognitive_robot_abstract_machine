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
from ..dataset.example_classes import KRROODOrientation, KRROODPosition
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
