"""
Tests of comparing attributes without a value in queries translated into SQL.
"""

from __future__ import annotations

import pytest
from sqlalchemy import exists as sqlalchemy_exists, literal, select
from sqlalchemy.orm import Session

from krrood.entity_query_language.factories import (
    an,
    and_,
    entity,
    exists,
    in_,
    not_,
    or_,
    variable,
)
from krrood.ormatic.data_access_objects.helper import to_data_access_object
from krrood.ormatic.eql_interface import eql_to_sql
from ..dataset.example_classes import KRROODOrientation
from ..dataset.semantic_world_like_classes import (
    Body,
    Container,
    Drawer,
    GraspConfig,
    Handle,
    MoveAction,
)

# %% test data


def store_orientations(*, session: Session) -> list[KRROODOrientation]:
    """
    :param session: The session of the database to fill.
    :return: Orientations told apart by ``x``, of which the third has no ``w``, stored
        in the database.
    """
    orientations = [
        KRROODOrientation(x=1.0, y=0.0, z=1.0, w=1.0),
        KRROODOrientation(x=2.0, y=0.0, z=1.0, w=2.0),
        KRROODOrientation(x=3.0, y=0.0, z=1.0, w=None),
    ]
    session.add_all(
        [
            to_data_access_object(source_object=orientation)
            for orientation in orientations
        ]
    )
    session.commit()
    return orientations


# %% comparisons and memberships


@pytest.mark.parametrize(
    "condition",
    [
        lambda orientation: orientation.w != 1.0,
        lambda orientation: orientation.w == None,
        lambda orientation: orientation.w != None,
        lambda orientation: orientation.w != orientation.z,
        lambda orientation: orientation.z != orientation.w,
        lambda orientation: orientation.w == orientation.w,
        lambda orientation: not_(orientation.w == 1.0),
        lambda orientation: not_(orientation.w != 1.0),
        lambda orientation: not_(orientation.w == orientation.z),
        lambda orientation: not_(not_(orientation.w == 1.0)),
        lambda orientation: not_(or_(orientation.w == 1.0, orientation.x == 2.0)),
        lambda orientation: not_(and_(orientation.w == 1.0, orientation.x == 1.0)),
        lambda orientation: in_(orientation.w, [1.0]),
        lambda orientation: in_(orientation.w, [None, 1.0]),
        lambda orientation: in_(orientation.w, [None]),
        lambda orientation: not_(in_(orientation.w, [1.0])),
        lambda orientation: not_(in_(orientation.w, [None, 1.0])),
        lambda orientation: not_(in_(orientation.w, [None])),
        lambda orientation: not_(in_(orientation.w, [])),
    ],
)
def test_attribute_without_a_value_is_compared_as_in_python(
    session, database, condition
):
    """
    A comparison with an attribute that is ``None`` selects the same objects from the
    database as from a domain of the same objects.
    """
    orientations = store_orientations(session=session)
    in_memory = variable(type_=KRROODOrientation, domain=orientations)
    stored = variable(type_=KRROODOrientation, domain=[])

    from_python = an(entity(in_memory).where(condition(in_memory))).evaluate()
    from_database = eql_to_sql(
        an(entity(stored).where(condition(stored))), session
    ).evaluate()

    assert [row.x for row in from_database] == [row.x for row in from_python]


@pytest.mark.parametrize(
    "condition",
    [
        lambda orientation: orientation.w != 1.0,
        lambda orientation: not_(orientation.w == 1.0),
    ],
)
def test_attribute_without_a_value_is_compared_inside_an_exists(
    session, database, condition
):
    """
    A comparison inside an ``exists`` holds for an attribute that is ``None`` too.
    """
    from ..dataset.ormatic_interface import BodyDAO

    session.add(BodyDAO(name="Body1", size=1))
    session.add(
        to_data_access_object(
            source_object=KRROODOrientation(x=1.0, y=0.0, z=0.0, w=None)
        )
    )
    session.commit()
    b = variable(type_=Body, domain=[])
    orientation = variable(type_=KRROODOrientation, domain=[])

    query = an(entity(b).where(exists(orientation, condition(orientation))))

    assert [body.name for body in eql_to_sql(query, session).evaluate()] == ["Body1"]


def test_flag_without_a_value_differs_from_true(session, database):
    """
    A flag that is ``None`` is not ``True``.
    """
    from ..dataset.ormatic_interface import DrawerDAO

    for correct in (True, False, None):
        drawer = Drawer(
            handle=Handle(name="Handle"),
            container=Container(name="Container"),
            correct=correct,
        )
        session.add(to_data_access_object(source_object=drawer))
    session.commit()

    drawer = variable(type_=Drawer, domain=[])
    query = an(entity(drawer).where(drawer.correct != True))

    assert [row.correct for row in eql_to_sql(query, session).evaluate()] == [
        False,
        None,
    ]


def test_equality_with_a_constant_stays_an_sql_equality(session, database):
    """
    An equality that is not negated stays a plain SQL equality, which databases answer
    from an index, although the attribute may be ``None``.
    """
    from ..dataset.ormatic_interface import KRROODOrientationDAO

    orientation = variable(type_=KRROODOrientation, domain=[])
    query = an(entity(orientation).where(orientation.w == 1.0))

    assert str(eql_to_sql(query, session).sql_query) == str(
        select(KRROODOrientationDAO).where(KRROODOrientationDAO.w == 1.0)
    )


def test_equality_inside_a_negated_exists_stays_an_sql_equality(session, database):
    """
    A negation around an ``exists`` leaves the equality inside it a plain SQL equality,
    since an ``exists`` is never ``NULL``.
    """
    from ..dataset.ormatic_interface import GraspConfigDAO, MoveActionDAO

    action = variable(type_=MoveAction, domain=[])
    grasp = variable(type_=GraspConfig, domain=[])
    query = an(entity(action).where(not_(exists(grasp, action.grasp_config == grasp))))
    grasps_of_action = (
        select(literal(1))
        .select_from(GraspConfigDAO)
        .where(MoveActionDAO._grasp_config_id == GraspConfigDAO.database_id)
    )

    assert str(eql_to_sql(query, session).sql_query) == str(
        select(MoveActionDAO).where(~sqlalchemy_exists(grasps_of_action))
    )
