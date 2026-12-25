"""
Tests of the columns a query translated into SQL can search for a text.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from krrood.entity_query_language.factories import an, contains, entity, variable
from krrood.ormatic.eql_interface import UnsupportedTextSearchError, eql_to_sql
from ..dataset.example_classes import EnumAction, PathAssociation, TestEnum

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
