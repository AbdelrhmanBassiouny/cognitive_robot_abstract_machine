"""
Tests for the wording of queries with rules.
"""

from __future__ import annotations

import pytest
from typing_extensions import Callable

from krrood.entity_query_language.factories import (
    add,
    alternative,
    deduced_variable,
    entity,
    inference,
    next_rule,
    refinement,
    set_of,
    variable,
)
from krrood.entity_query_language.query.query import Query
from krrood.entity_query_language.rules.conclusion_selector import (
    Alternative,
    Refinement,
)
from krrood.entity_query_language.verbalization.exceptions import (
    UnverbalizableExpressionError,
)
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from ..test_core.test_rule_tree_decomposition import LabelledThing

# %% every rule is said


def test_a_single_rule_says_its_condition_and_its_conclusion():
    """
    A query with one rule says what the rule concludes, not only when it applies.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 0)
    with query:
        add(thing.label, "positive")

    assert verbalize_expression(query) == (
        "Find a LabelledThing by these rules: if its size is greater than 0, then its "
        "label is 'positive'"
    )


def test_every_kind_of_rule_says_how_it_relates_to_the_rules_before_it():
    """
    Refinements follow the rule they refine in parentheses, alternatives apply
    otherwise, and next rules apply as well, with alternatives of their own.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 2)
    with query:
        add(thing.label, "large")
        with refinement(thing.size > 7):
            add(thing.label, "huge")
        with refinement(thing.size == 3):
            add(thing.label, "three")
        with alternative(thing.size > 1):
            add(thing.label, "medium")
        with next_rule(thing.size > 0):
            add(thing.label, "positive")
            with refinement(thing.size == 5):
                add(thing.label, "five")
        with alternative(thing.size < 0):
            add(thing.label, "negative")

    assert verbalize_expression(query) == (
        "Find a LabelledThing by these rules: "
        "if its size is greater than 2, then its label is 'large' "
        "(but if its size is greater than 7, then its label is 'huge', "
        "otherwise if its size is 3, then its label is 'three'), "
        "otherwise if its size is greater than 1, then its label is 'medium', "
        "and also if its size is greater than 0, then its label is 'positive' "
        "(but if its size is 5, then its label is 'five'), "
        "otherwise if its size is less than 0, then its label is 'negative'"
    )


def test_deduced_variables_of_one_type_are_told_apart():
    """
    The conclusions of a rule name the selected variable they are about, also when two
    of them have the same type.
    """
    thing = variable(LabelledThing, domain=[])
    name, colour = deduced_variable(str), deduced_variable(str)
    query = set_of(name, colour).where(thing.size > 0)
    with query:
        add(name, "ball")
        add(colour, "red")

    assert verbalize_expression(query) == (
        "Find a Text and another Text by these rules: if the size of a LabelledThing is "
        "greater than 0, then the Text is 'ball' and the other Text is 'red'"
    )


def test_an_order_is_said_after_the_rules():
    """
    What else a query asks for is still said.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 0).ordered_by(variable=thing.size)
    with query:
        add(thing.label, "positive")

    assert verbalize_expression(query) == (
        "Report LabelledThings by these rules: if their sizes are greater than 0, then "
        "their labels are 'positive', ordered by their sizes from lowest to highest"
    )


# %% rules without a wording


def _alternative_to_all_rules() -> Query:
    """
    :return: A query whose last rule is an alternative to a rule and its next rule.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 2)
    with query:
        add(thing.label, "large")
        with next_rule(thing.size > 1):
            add(thing.label, "medium")
    with Alternative.insert_at(thing.size > 0, anchor=query._conditions_root_):
        add(thing.label, "small")
    return query


def _refinement_of_all_rules() -> Query:
    """
    :return: A query whose last rule refines a rule and its alternative.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 2)
    with query:
        add(thing.label, "large")
        with alternative(thing.size > 1):
            add(thing.label, "medium")
    with Refinement.insert_at(thing.size == 5, anchor=query._conditions_root_):
        add(thing.label, "five")
    return query


def _rule_without_a_conclusion() -> Query:
    """
    :return: A query whose first rule concludes nothing.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 0)
    with query:
        with refinement(thing.size > 1):
            add(thing.label, "large")
    return query


def _rules_without_a_condition() -> Query:
    """
    :return: A query with rules but without a condition.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing)
    with query:
        add(thing.label, "any")
        with refinement(thing.size > 1):
            add(thing.label, "large")
    return query


def _rules_of_a_selected_query() -> Query:
    """
    :return: A query that selects from a query with rules.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(thing).where(thing.size > 0)
    with query:
        add(thing.label, "positive")
    return entity(query)


def _rules_about_an_inferred_object() -> Query:
    """
    :return: A query with rules that selects an object it infers.
    """
    thing = variable(LabelledThing, domain=[])
    query = entity(inference(LabelledThing)(size=thing.size)).where(thing.size > 0)
    with query:
        add(thing.label, "positive")
    return query


@pytest.mark.parametrize(
    "create_query",
    [
        _alternative_to_all_rules,
        _refinement_of_all_rules,
        _rule_without_a_conclusion,
        _rules_without_a_condition,
        _rules_of_a_selected_query,
        _rules_about_an_inferred_object,
    ],
)
def test_rules_without_a_wording_raise_an_error(create_query: Callable[[], Query]):
    """
    A rule that cannot be said is never left out silently.
    """
    with pytest.raises(UnverbalizableExpressionError):
        verbalize_expression(create_query())
