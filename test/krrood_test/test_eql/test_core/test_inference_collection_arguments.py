"""
Inference that builds a value from collections whose elements are expressions.
"""

from __future__ import annotations

from krrood.entity_query_language.factories import an, inference, variable_from
from ...dataset.instantiated_variable_operations import Labelled

# %% sequences


def test_expressions_in_a_tuple_argument_are_evaluated_per_binding():
    number = variable_from([1, 2])
    built = inference(Labelled)(values=(number, "fixed"), labels={})
    assert built.tolist() == [
        Labelled(values=(1, "fixed"), labels={}),
        Labelled(values=(2, "fixed"), labels={}),
    ]


def test_a_list_argument_keeps_its_type():
    number = variable_from([3])
    built = inference(Labelled)(values=[number], labels={})
    assert built.tolist() == [Labelled(values=[3], labels={})]


def test_every_binding_gets_a_list_of_its_own():
    """
    Two bindings with equal elements never share one list, which either could change.
    """
    number = variable_from([1, 1])
    first, second = inference(Labelled)(values=[number], labels={}).tolist()
    assert first.values == second.values
    assert first.values is not second.values


def test_expressions_in_a_nested_tuple_are_evaluated():
    number = variable_from([4])
    built = inference(Labelled)(values=((number,), 5), labels={})
    assert built.tolist() == [Labelled(values=((4,), 5), labels={})]


def test_a_tuple_argument_without_expressions_is_passed_as_it_is():
    values = (1, 2)
    built = inference(Labelled)(values=values, labels={})
    (result,) = built.tolist()
    assert result.values is values


# %% mappings


def test_expressions_in_dict_keys_and_values_are_evaluated_per_binding():
    number = variable_from([1, 2])
    built = inference(Labelled)(values=(), labels={number: number * 10})
    assert built.tolist() == [
        Labelled(values=(), labels={1: 10}),
        Labelled(values=(), labels={2: 20}),
    ]


def test_elements_of_one_collection_share_the_binding_of_their_variable():
    number = variable_from([1, 2])
    built = an(inference(Labelled)(values=(number,), labels={number: "x"}))
    assert built.tolist() == [
        Labelled(values=(1,), labels={1: "x"}),
        Labelled(values=(2,), labels={2: "x"}),
    ]
