"""
A single value or pattern stated for a field that holds a collection: some element of
the collection is that value or matches that pattern.
"""

from __future__ import annotations

from collections import deque

import numpy as np
import pytest
from typing_extensions import Any

from krrood.entity_query_language.backends import EntityQueryLanguageBackend
from krrood.entity_query_language.factories import (
    a,
    exists,
    set_of,
    variable,
    variable_from,
)
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ..dataset.classes_with_generic import FirstGeneric
from ..dataset.set_patterns import (
    DimmableLight,
    Light,
    LightColour,
    LightRack,
    LightStore,
    LightTag,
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
        notes=list(colours),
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


def test_a_variable_stated_for_two_collections_is_an_element_of_both():
    light = variable(Light, domain=[RED, BLUE])
    apart = LightStore(name="apart", light_set={RED}, light_list=[BLUE])
    query = a(LightStore)(light_set=light, light_list=light)
    names = [store.name for store in query.from_(domain=[*STORES, apart]).evaluate()]
    assert names == ["RED BLUE", "RED BLUE", "BLUE RED", "BLUE RED", "BLUE"]


def test_the_leaves_are_the_values_of_elements_and_the_fields_of_their_patterns():
    query = a(LightStore)(labels="RED", light_set=a(Light)(colour=LightColour.RED))
    assert [
        attribute_match.name_from_variable_access_path
        for attribute_match in query._matches_with_variables_
    ] == ["LightStore.labels", "LightStore.light_set.colour"]


def test_a_quantifier_evaluated_alone_sees_the_variables_of_the_match_it_restricts():
    light = variable(Light, domain=[RED, BLUE])
    element = variable(Light, domain=[RED, BLUE])
    some_element_is_the_light = exists(element, element == light)
    store = a(LightStore)(light_set=light).from_(domain=STORES)
    names = store.where(some_element_is_the_light).name
    assert some_element_is_the_light._root_ is names
    assert len(list(some_element_is_the_light.evaluate())) == 2


# %% what states the whole collection still does


def test_a_list_of_patterns_matches_by_position():
    red_first = [a(Light)(colour=LightColour.RED), ...]
    assert selected_names(light_list=red_first) == ["RED BLUE"]


@pytest.mark.parametrize(
    "collection",
    [
        {BLUE},
        deque([BLUE]),
        {"last": BLUE}.values(),
        np.array([BLUE]),
        variable(set, domain=[{BLUE}]),
        variable(deque, domain=[deque([BLUE])]),
        variable_from([[BLUE]]),
        variable(LightRack, domain=[LightRack(lights={BLUE})]).lights,
        variable(LightStore, domain=[LightStore(name="", notes=[BLUE])]).notes,
    ],
    ids=[
        "set",
        "deque",
        "values of a dictionary",
        "array",
        "variable of sets",
        "variable of deques",
        "variable of no type",
        "field",
        "field of undeclared type",
    ],
)
def test_a_collection_is_the_whole_collection(collection):
    assert selected_names(light_set=collection) == ["BLUE"]


def test_a_value_of_a_field_of_undeclared_type_is_the_whole_value():
    assert selected_names(notes="RED") == []
    assert selected_names(notes=["BLUE"]) == ["BLUE"]


def test_a_value_of_a_field_typed_by_a_type_variable_is_the_whole_value():
    holder = FirstGeneric(attribute_using_generic=[1])
    of_the_element = a(FirstGeneric)(attribute_using_generic=1)
    of_the_whole = a(FirstGeneric)(attribute_using_generic=[1])
    assert list(of_the_element.from_(domain=[holder]).evaluate()) == []
    assert list(of_the_whole.from_(domain=[holder]).evaluate()) == [holder]


@pytest.mark.parametrize(
    "stated, held",
    [
        ({"number": 1}, 1),
        ({"text": "abc"}, "abc"),
        ({"lights": RED}, RED),
        ({"lights": a(Light)(colour=LightColour.RED)}, RED),
        ({"number": [1]}, [1]),
    ],
    ids=["number", "text", "light", "pattern", "list"],
)
def test_a_field_of_one_value_or_a_collection_is_compared_as_a_whole(stated, held):
    [field_name] = stated
    tag = LightTag(**{field_name: held})
    query = a(LightTag)(**stated).from_(domain=[tag, LightTag()])
    assert list(query.evaluate()) == [tag]


def test_text_that_may_also_be_a_list_is_not_found_by_its_letters():
    tags = [LightTag(text="abc"), LightTag(text=["a"])]
    assert list(a(LightTag)(text="a").from_(domain=tags).evaluate()) == []


def test_none_is_an_absent_collection():
    assert selected_names(optional_lights=None) == [""]


# %% wording


def test_a_pattern_of_some_element_is_said_as_an_existing_element():
    query = a(LightRack)(lights=a(Light)(colour=LightColour.RED))
    assert verbalize_expression(query, backend=EntityQueryLanguageBackend()) == (
        "Find a LightRack given that there exists the lights of the LightRack such "
        "that the colour of the lights of the lights of the LightRack is RED"
    )
