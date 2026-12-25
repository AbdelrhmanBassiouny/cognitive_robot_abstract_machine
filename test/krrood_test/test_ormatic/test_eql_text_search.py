"""
Tests of the columns a query translated into SQL can search for a text.
"""

from __future__ import annotations

from enum import Enum, StrEnum
from pathlib import Path

import pytest

from krrood.entity_query_language.factories import (
    an,
    contains,
    entity,
    in_,
    not_,
    variable,
)
from krrood.ormatic.eql_interface import UnsupportedTextSearchError, eql_to_sql
from ..dataset.example_classes import (
    EnumAction,
    NamedNumbers,
    PathAssociation,
    TestEnum,
)
from ..dataset.semantic_world_like_classes import Body


# %% texts of classes derived from str


class BodyName(StrEnum):
    """
    Texts named by the members of a :class:`~enum.StrEnum`.
    """

    HAND = "Hand"
    """
    A part of the name of one body.
    """


class MixedInBodyName(str, Enum):
    """
    Texts named by the members of an enum with ``str`` mixed in, which prints as its
    member's name.
    """

    HAND = "Hand"
    """
    A part of the name of one body.
    """


class TextOfASubclass(str):
    """
    A text of a class derived from ``str``.
    """


# %% columns that store a text


def test_a_path_column_can_be_searched_for_a_text(session, database):
    """
    A column of paths stores their text, which is searched like any other.
    """
    from ..dataset.ormatic_interface import PathAssociationDAO

    paths = [Path("/data/bowl_1.stl"), Path("/data/bowlX1.stl")]
    session.add_all([PathAssociationDAO(path=path) for path in paths])
    session.commit()

    association = variable(type_=PathAssociation, domain=[])
    query = an(entity(association).where(contains(association.path, "bowl_")))

    assert [row.path for row in eql_to_sql(query, session).evaluate()] == paths[:1]


# %% searches for a text of a class derived from str


@pytest.mark.parametrize(
    "text", [BodyName.HAND, MixedInBodyName.HAND, TextOfASubclass("Hand")]
)
@pytest.mark.parametrize(
    "condition, selected_names",
    [
        (lambda name, text: contains(name, text), ["RightHand"]),
        (lambda name, text: in_(text, name), ["RightHand"]),
        (lambda name, text: not_(contains(name, text)), ["Han"]),
        (lambda name, text: contains(text, name), ["Han"]),
    ],
)
def test_a_text_of_a_subclass_is_searched_by_its_characters(
    session, database, text, condition, selected_names
):
    """
    A member of an enum of texts, or any other text of a class derived from ``str``, is
    searched as the text it is.
    """
    from ..dataset.ormatic_interface import BodyDAO

    session.add_all([BodyDAO(name=name, size=1) for name in ("RightHand", "Han")])
    session.commit()

    body = variable(type_=Body, domain=[])
    query = an(entity(body).where(condition(body.name, text)))

    assert [row.name for row in eql_to_sql(query, session).evaluate()] == selected_names


# %% columns that store something else


@pytest.mark.parametrize("searches_in_the_enum", [True, False])
def test_a_text_search_refuses_an_enum_column(session, database, searches_in_the_enum):
    """
    A column of enum members stores their full names, so a search for a text would not
    look at their values.
    """
    action = variable(type_=EnumAction, domain=[])
    text = TestEnum.OPTION_A.value
    condition = (
        contains(action.enum, text)
        if searches_in_the_enum
        else contains(text, action.enum)
    )

    with pytest.raises(UnsupportedTextSearchError):
        eql_to_sql(an(entity(action).where(condition)), session)


def test_a_search_for_a_number_in_a_list_is_refused(session, database):
    """
    A list of numbers is stored as one text, in which the search for a number would also
    find other numbers with the same digits.
    """
    from ..dataset.ormatic_interface import NamedNumbersDAO

    named_numbers = variable(type_=NamedNumbers, domain=[])
    query = an(entity(named_numbers).where(contains(named_numbers.numbers, 2)))

    with pytest.raises(UnsupportedTextSearchError) as refused:
        eql_to_sql(query, session)
    assert str(NamedNumbersDAO.numbers) in refused.value.error_message()
