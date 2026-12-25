"""
Queries and rule trees that a program looks into and changes, before, between and while
they are asked.

Each change is compared with the same thing freshly written.
"""

from __future__ import annotations

from copy import deepcopy

from typing_extensions import Any

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.variable import Literal
from krrood.entity_query_language.core.mapped_variable import Attribute
from krrood.entity_query_language.factories import (
    NodeDescendants,
    a,
    add,
    alternative,
    and_,
    deduced_variable,
    entity,
    inference,
    refinement,
    variable,
    variable_from,
)
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.entity_query_language.predicate import HasType, symbolic_function
from krrood.entity_query_language.rules.conclusion_selector import (
    Alternative,
    Refinement,
)

from showing import Shown, names_of
from workshop import Alarm, Part, make_workshop

# %% the trees that are changed


def _first_rule(*, parts: list[Part]) -> tuple[Any, Any, Any]:
    """
    :param parts: The parts it is about.
    :return: A query with one rule, above 70 "cool it", its part and its conclusion.
    """
    part = variable(Part, parts)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 70)
    with query:
        add(alarm, inference(Alarm)(part=part, text="cool it"))
    return query, part, alarm


def _said(*, query: Any) -> list[tuple[str, str]]:
    """
    :param query: A query that concludes alarms.
    :return: The part and the text of each, in order.
    """
    return sorted((alarm.part.name, alarm.text) for alarm in query.tolist())


def _written_in_one_go(*, parts: list[Part]) -> list[tuple[str, str]]:
    """
    :param parts: The parts it is about.
    :return: What the rule says with an exception for checked parts and an alternative
        for those above 60, all written at once.
    """
    query, part, alarm = _tree_in_one_go(parts=parts)
    return _said(query=query)


def _tree_in_one_go(*, parts: list[Part]) -> tuple[Any, Any, Any]:
    """
    :param parts: The parts it is about.
    :return: The query, its part and its conclusion.
    """
    part = variable(Part, parts)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 70)
    with query:
        add(alarm, inference(Alarm)(part=part, text="cool it"))
        with refinement(part.checked):
            add(alarm, inference(Alarm)(part=part, text="leave it"))
        with alternative(part.temperature > 60):
            add(alarm, inference(Alarm)(part=part, text="watch it"))
    return query, part, alarm


# %% looking into it


def ask_a_query_about_a_query() -> Shown:
    """
    Which comparisons a query makes, asked with a query.
    """
    part = variable(Part, [])
    query = entity(part).where(and_(part.temperature > 70, part.weight < 3))
    query.build()
    node = variable(SymbolicExpression, [*query._conditions_root_._descendants_])
    found = a(entity(node).where(HasType(variable=node, types_=Comparator))).tolist()
    return Shown(should_be=["<", ">"], came_out=sorted(str(one) for one in found))


def ask_a_query_which_rules_read_an_attribute() -> Shown:
    """
    Of a rule tree with three conditions, the comparisons that read the temperature.
    """
    query, _, _ = _tree_in_one_go(parts=[])
    node = variable(SymbolicExpression, [*query._conditions_root_._descendants_])
    below = variable_from(NodeDescendants(node=node))
    found = a(
        entity(node)
        .where(
            HasType(variable=node, types_=Comparator),
            HasType(variable=below, types_=Attribute),
            attribute_name(node=below) == "temperature",
        )
        .distinct()
    ).tolist()
    return Shown(should_be=2, came_out=len(found))


@symbolic_function
def attribute_name(node: SymbolicExpression) -> str:
    """
    :param node: A piece of a query that reads an attribute.
    :return: The name of the attribute; a query cannot read it itself, since names with
        an underscore in front are closed to it.
    """
    return node._attribute_name_


# %% changing it between two evaluations


def add_a_condition() -> Shown:
    """
    Hot parts; then also light ones only.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = entity(part).where(part.temperature > 70)
    query.tolist()
    query.where(part.weight < 4)
    return Shown(
        should_be=names_of(
            one for one in parts if one.temperature > 70 and one.weight < 4
        ),
        came_out=names_of(query.tolist()),
    )


def change_a_number() -> Shown:
    """
    Hot parts; then the 70 becomes an 80.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = entity(part).where(part.temperature > 70)
    query.tolist()
    [condition] = query._where_builder_.conditions
    condition._replace_child_(
        old_child=condition.right, new_child=Literal(_value_=80, _type_=int)
    )
    query._mark_dirty_()
    return Shown(
        should_be=names_of(one for one in parts if one.temperature > 80),
        came_out=names_of(query.tolist()),
    )


def remove_a_condition() -> Shown:
    """
    Hot and light parts; then the lightness is taken out again.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = entity(part).where(part.temperature > 70, part.weight < 4)
    query.tolist()
    query._where_builder_.conditions = query._where_builder_.conditions[:1]
    query._mark_dirty_()
    return Shown(
        should_be=names_of(one for one in parts if one.temperature > 70),
        came_out=names_of(query.tolist()),
    )


def add_an_exception_and_an_alternative_later() -> Shown:
    """
    One rule is asked; then both others are added in a second "with".
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _first_rule(parts=parts)
    query.tolist()
    with query:
        with refinement(part.checked):
            add(alarm, inference(Alarm)(part=part, text="leave it"))
        with alternative(part.temperature > 60):
            add(alarm, inference(Alarm)(part=part, text="watch it"))
    return Shown(should_be=_written_in_one_go(parts=parts), came_out=_said(query=query))


def add_them_one_at_a_time() -> Shown:
    """
    One rule is asked; the exception is added and asked, then the alternative.
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _first_rule(parts=parts)
    query.tolist()
    with query:
        with refinement(part.checked):
            add(alarm, inference(Alarm)(part=part, text="leave it"))
    query.tolist()
    with query:
        with alternative(part.temperature > 60):
            add(alarm, inference(Alarm)(part=part, text="watch it"))
    return Shown(should_be=_written_in_one_go(parts=parts), came_out=_said(query=query))


def add_a_second_conclusion_later() -> Shown:
    """
    One rule is asked; then it gets a second conclusion in a second "with".
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _first_rule(parts=parts)
    query.tolist()
    with query:
        add(alarm, inference(Alarm)(part=part, text="write it down"))
    hot = [one.name for one in parts if one.temperature > 70]
    return Shown(
        should_be=sorted(
            (name, text) for name in hot for text in ("cool it", "write it down")
        ),
        came_out=_said(query=query),
    )


def add_the_first_conclusion_last() -> Shown:
    """
    The exception is written first, the conclusion of the rule itself in a second
    "with".
    """
    _, parts = make_workshop(parts=30)
    part, alarm = variable(Part, parts), deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 70)
    with query:
        with refinement(part.weight > 5):
            add(alarm, inference(Alarm)(part=part, text="scrap it"))
    with query:
        add(alarm, inference(Alarm)(part=part, text="cool it"))
    return Shown(
        should_be=sorted(
            (one.name, "scrap it" if one.weight > 5 else "cool it")
            for one in parts
            if one.temperature > 70
        ),
        came_out=_said(query=query),
    )


def two_conclusions_written_at_once() -> Shown:
    """
    One rule with two conclusions from the start.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 70)
    with query:
        add(alarm, inference(Alarm)(part=part, text="cool it"))
        add(alarm, inference(Alarm)(part=part, text="write it down"))
    hot = [one.name for one in parts if one.temperature > 70]
    return Shown(
        should_be=sorted(
            (name, text) for name in hot for text in ("cool it", "write it down")
        ),
        came_out=_said(query=query),
    )


def add_an_exception_at_a_chosen_rule() -> Shown:
    """
    The exception goes to the first rule by naming that rule's condition.
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _first_rule(parts=parts)
    first = query._conditions_root_
    with Alternative.insert_at(part.temperature > 60, anchor=first):
        add(alarm, inference(Alarm)(part=part, text="watch it"))
    query.tolist()
    with Refinement.insert_at(part.checked, anchor=first):
        add(alarm, inference(Alarm)(part=part, text="leave it"))
    return Shown(should_be=_written_in_one_go(parts=parts), came_out=_said(query=query))


def add_a_condition_to_a_rule_tree() -> Shown:
    """
    The whole tree; then only for light parts.
    """
    _, parts = make_workshop(parts=30)
    query, part, _ = _tree_in_one_go(parts=parts)
    query.where(part.weight < 4)
    light = [one for one in parts if one.weight < 4]
    return Shown(should_be=_written_in_one_go(parts=light), came_out=_said(query=query))


def remove_a_rule() -> Shown:
    """
    The exception is taken out of the tree: what it replaced speaks again.

    There is no function for it; the piece above it is put back by hand.
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _tree_in_one_go(parts=parts)
    query.tolist()
    [exception] = [
        node
        for node in query._conditions_root_._descendants_
        if isinstance(node, Refinement)
    ]
    exception._parent_._replace_child_(old_child=exception, new_child=exception.left)
    expected = sorted(
        (one.name, "cool it" if one.temperature > 70 else "watch it")
        for one in parts
        if one.temperature > 60
    )
    return Shown(should_be=expected, came_out=_said(query=query))


def undo() -> Shown:
    """
    A copy taken before the change still answers as before.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = entity(part).where(part.temperature > 70)
    before = names_of(query.tolist())
    kept = deepcopy(query)
    query.where(part.weight < 4)
    query.tolist()
    return Shown(should_be=before, came_out=names_of(kept.tolist()))


# %% changing it while it runs


def add_a_condition_while_it_runs() -> Shown:
    """
    After the first answer the query also asks for lightness.

    Do the answers that follow obey?
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = entity(part).where(part.temperature > 70)
    answers = query.evaluate()
    first = next(iter(answers))
    query.where(part.weight < 4)
    rest = [one.name for one in answers]
    later = [one for one in parts if one.temperature > 70 and one is not first]
    return Shown(
        should_be=[one.name for one in later if one.weight < 4],
        came_out=rest,
        detail=[one.name for one in later],
    )


def add_a_rule_while_it_runs() -> Shown:
    """
    After the first alarm the tree gets an exception for checked parts.

    Do the alarms that follow obey?
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _first_rule(parts=parts)
    answers = iter(query.evaluate())
    first = next(answers)
    with query:
        with refinement(part.checked):
            add(alarm, inference(Alarm)(part=part, text="leave it"))
    rest = [(one.part.name, one.text) for one in answers]
    return Shown(
        should_be=[
            (one.name, "leave it" if one.checked else "cool it")
            for one in parts
            if one.temperature > 70 and one is not first.part
        ],
        came_out=rest,
    )


def a_rule_that_adds_a_rule() -> Shown:
    """
    A conclusion of the tree is itself a new rule, which a program puts into the tree:

    when an old machine makes a hot part, watch parts above 60 as well.
    """
    _, parts = make_workshop(parts=30)
    query, part, alarm = _first_rule(parts=parts)
    if any(one.part.made_by.age > 3 for one in query.tolist()):
        with query:
            with alternative(part.temperature > 60):
                add(alarm, inference(Alarm)(part=part, text="watch it"))
    return Shown(
        should_be=sorted(
            (one.name, "cool it" if one.temperature > 70 else "watch it")
            for one in parts
            if one.temperature > 60
        ),
        came_out=_said(query=query),
    )
