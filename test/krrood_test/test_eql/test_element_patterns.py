"""
A single value or pattern stated for a field that holds a collection: some element of
the collection is that value or matches that pattern.
"""

from __future__ import annotations

import pytest
from typing_extensions import Any

from krrood.entity_query_language.backends import EntityQueryLanguageBackend
from krrood.entity_query_language.factories import a, set_of, variable, variable_from
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ..dataset.set_patterns import (
    DimmableLight,
    Light,
    LightColour,
    LightRack,
    LightStore,
)

# %% stores to select from

RED = Light(colour=LightColour.RED)
BLUE = DimmableLight(colour=LightColour.BLUE)


def store_of(*lights: Light) -> LightStore:
    """
    :param lights: The lights the store holds in every collection.
    :return: The store, named and labelled after the colours of its lights.
    """
    colours = tuple(light.colour.name for light in lights)
    return LightStore(
        name=" ".join(colours),
        light_set=set(lights),
        light_list=list(lights),
        optional_lights=set(lights),
        racks=[LightRack(lights=set(lights))],
        labels=colours,
    )


STORES = [store_of(RED, BLUE), store_of(BLUE, RED), store_of(BLUE), LightStore(name="")]


def selected_names(**pattern: Any) -> list[str]:
    """
    :param pattern: The pattern of a store.
    :return: The names of the stores it selects, one per result.
    """
    query = a(LightStore)(**pattern).from_(domain=STORES)
    return [store.name for store in query.evaluate()]


every_collection = pytest.mark.parametrize(
    "field_name", ["light_set", "light_list", "optional_lights", "lights"]
)
"""
A set, a list, an optional set that is absent in one store, and a property.
"""


# %% some element is the value or matches the pattern


@every_collection
@pytest.mark.parametrize(
    "value",
    [RED, variable(Light, domain=[RED]), a(Light)(colour=LightColour.RED)],
    ids=["value", "variable", "pattern"],
)
def test_some_element_is_the_value_or_matches_the_pattern(field_name, value):
    assert selected_names(**{field_name: value}) == ["RED BLUE", "BLUE RED"]


@every_collection
def test_a_pattern_stating_nothing_selects_each_owner_of_an_element_once(field_name):
    assert selected_names(**{field_name: a(Light)}) == ["RED BLUE", "BLUE RED", "BLUE"]


def test_a_string_is_an_element_rather_than_a_collection():
    assert selected_names(labels="RED") == ["RED BLUE", "BLUE RED"]


def test_a_pattern_of_a_subclass_needs_an_element_of_that_class():
    query = a(LightStore)(light_set=a(DimmableLight))
    stores = [store_of(RED), store_of(BLUE)]
    assert list(query.from_(domain=stores).evaluate()) == stores[1:]


def test_patterns_nest_through_several_collections():
    red_rack = a(LightRack)(lights=a(Light)(colour=LightColour.RED))
    assert selected_names(racks=red_rack) == ["RED BLUE", "BLUE RED"]


def test_a_variable_selected_with_its_owner_is_an_element_of_it():
    light = variable(Light, domain=[RED, BLUE])
    store = a(LightStore)(light_set=light).from_(domain=STORES[1:])
    rows = {(row[store].name, row[light]) for row in set_of(store, light).evaluate()}
    assert rows == {("BLUE RED", RED), ("BLUE RED", BLUE), ("BLUE", BLUE)}


# %% what states the whole collection still does


def test_a_list_of_patterns_matches_by_position():
    red_first = [a(Light)(colour=LightColour.RED), ...]
    assert selected_names(light_list=red_first) == ["RED BLUE"]


@pytest.mark.parametrize(
    "collection",
    [
        {BLUE},
        variable(set, domain=[{BLUE}]),
        variable_from([[BLUE]]),
        variable(LightRack, domain=[LightRack(lights={BLUE})]).lights,
    ],
    ids=["value", "variable of collections", "variable of no type", "field"],
)
def test_a_collection_is_the_whole_collection(collection):
    assert selected_names(light_set=collection) == ["BLUE"]


def test_none_is_an_absent_collection():
    assert selected_names(optional_lights=None) == [""]


# %% wording


def test_a_pattern_of_some_element_is_said_as_an_existing_element():
    query = a(LightRack)(lights=a(Light)(colour=LightColour.RED))
    assert verbalize_expression(query, backend=EntityQueryLanguageBackend()) == (
        "Find a LightRack given that there exists the lights of the LightRack such "
        "that the colour of the lights of the lights of the LightRack is RED"
    )
