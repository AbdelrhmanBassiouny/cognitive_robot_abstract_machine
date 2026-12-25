"""
A query put into words, and words or source text turned back into a query.

Whether a sentence is good is a matter of taste. Whether two questions with different
answers get different sentences is not, so most programs check that.
"""

from __future__ import annotations

import ast

from typing_extensions import Any

from krrood.entity_query_language import factories
from krrood.entity_query_language.factories import (
    a,
    add,
    and_,
    average,
    deduced_variable,
    entity,
    exists,
    for_all,
    get_false_statements,
    inference,
    literal,
    not_,
    or_,
    refinement,
    set_of,
    variable,
)
from krrood.entity_query_language.source_emission import (
    ConditionEmissionContext,
    ConditionSourceEmitter,
)
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression

from programs.asked_of_a_database import is_hot
from showing import Shown, names_of
from workshop import Alarm, Machine, Part, make_workshop

# %% two questions, two sentences


def _differ(*, first: Any, second: Any) -> Shown:
    """
    :param first: A question.
    :param second: One with other answers.
    :return: That the sentences differ, with both sentences.
    """
    sentences = (verbalize_expression(first), verbalize_expression(second))
    return Shown(
        should_be="two sentences",
        came_out=("two sentences" if sentences[0] != sentences[1] else "one sentence"),
        detail=sentences,
    )


def simple_question() -> Shown:
    """
    Parts hotter than their machine's limit.
    """
    part = variable(Part)
    return Shown(
        should_be="Find a Part whose temperature is greater than the limit of its machine",
        came_out=verbalize_expression(
            a(entity(part).where(part.temperature > part.made_by.limit))
        ),
        judged_right=True,
    )


def and_before_or() -> Shown:
    """
    Hot, or heavy and checked; against hot or heavy, and checked.
    """
    part = variable(Part)
    hot, heavy = part.temperature > 70, part.weight > 5
    other = variable(Part)
    return _differ(
        first=a(entity(part).where(or_(hot, and_(heavy, part.checked)))),
        second=a(
            entity(other).where(
                and_(or_(other.temperature > 70, other.weight > 5), other.checked)
            )
        ),
    )


def reach_of_not() -> Shown:
    """
    Not both hot and heavy; against not hot, and heavy.
    """
    part, other = variable(Part), variable(Part)
    return _differ(
        first=a(entity(part).where(not_(and_(part.temperature > 70, part.weight > 5)))),
        second=a(
            entity(other).where(and_(not_(other.temperature > 70), other.weight > 5))
        ),
    )


def order_of_all_and_one() -> Shown:
    """
    For every machine there is a hot part; against one part that is hot for all.
    """
    machine, part = variable(Machine), variable(Part)
    other_machine, other_part = variable(Machine), variable(Part)
    return _differ(
        first=for_all(machine, exists(part, part.temperature > machine.limit)),
        second=exists(
            other_part,
            for_all(other_machine, other_part.temperature > other_machine.limit),
        ),
    )


def two_things_of_one_kind() -> Shown:
    """
    A part heavier than another; against a part lighter than another.
    """
    part, heavier = variable(Part), variable(Part)
    first, lighter = variable(Part), variable(Part)
    return _differ(
        first=a(entity(part).where(exists(heavier, part.weight > heavier.weight))),
        second=a(entity(first).where(exists(lighter, lighter.weight > first.weight))),
    )


def averages() -> Shown:
    """
    The average temperature for each machine.
    """
    part = variable(Part)
    return Shown(
        should_be="For each machine, the average temperature of its parts",
        came_out=verbalize_expression(
            a(
                set_of(part.made_by.name, average(part.temperature)).grouped_by(
                    part.made_by.name
                )
            )
        ),
        judged_right=False,
    )


def rule() -> Shown:
    """
    An alarm for every hot part nobody checked.
    """
    part = variable(Part)
    return Shown(
        should_be="If a Part's temperature is above 80 and it is not checked, there is an Alarm about it",
        came_out=verbalize_expression(
            a(
                entity(inference(Alarm)(part=part)).where(
                    part.temperature > 80, not_(part.checked)
                )
            )
        ),
        judged_right=True,
    )


def rule_tree() -> Shown:
    """
    A rule with an exception: does the sentence say either?
    """
    part = variable(Part)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 70)
    with query:
        add(alarm, inference(Alarm)(part=part, text="cool it"))
        with refinement(part.checked):
            add(alarm, inference(Alarm)(part=part, text="leave it"))
    return Shown(
        should_be="a sentence with the 70, the exception and both conclusions",
        came_out=verbalize_expression(query),
        judged_right=False,
    )


def python_function() -> Shown:
    """
    A condition that is a Python function: does the sentence say what it checks?
    """
    part = variable(Part)
    return Shown(
        should_be="a sentence with 70 in it",
        came_out=verbalize_expression(a(entity(part).where(is_hot(part=part)))),
        judged_right=False,
    )


def why_not_in_words() -> Shown:
    """
    The condition that failed for one part, in words, with the value it had.
    """
    _, parts = make_workshop(parts=1)
    part = literal(parts[0])
    [false] = get_false_statements(part.temperature > part.made_by.limit)
    sentence = verbalize_expression(false)
    return Shown(
        should_be=(True, True),
        came_out=("temperature" in sentence, "40" in sentence),
        detail=sentence,
    )


# %% text turned back into a query


def _written_as_source(*, condition: Any, part: Any) -> str:
    """
    :param condition: A condition about one part.
    :param part: The part it is about.
    :return: The condition as Python text.
    """
    context = ConditionEmissionContext(variable_names_by_id={part._id_: "part"})
    return ast.unparse(
        ConditionSourceEmitter.emit_source(subject=condition, context=context)
    )


def source_text_and_back() -> Shown:
    """
    A condition written out as Python text and read again gives the same answers.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    condition = or_(
        and_(part.temperature > 70, not_(part.checked)),
        part.temperature > part.made_by.limit,
    )
    text = _written_as_source(condition=condition, part=part)
    again = eval(text, vars(factories) | {"part": part})
    return Shown(
        should_be=names_of(a(entity(part).where(condition)).tolist()),
        came_out=names_of(a(entity(part).where(again)).tolist()),
    )


def source_text_of_there_is_one() -> Shown:
    """
    The same for a condition with exists.
    """
    _, parts = make_workshop(parts=3)
    part, other = variable(Part, parts), variable(Part, parts)
    text = _written_as_source(
        condition=exists(other, other.weight > part.weight), part=part
    )
    return Shown(should_be="a text with exists in it", came_out=text)


def source_text_of_a_sum() -> Shown:
    """
    The same for a condition with a sum.
    """
    part = variable(Part)
    text = _written_as_source(condition=part.temperature + 10 > 70, part=part)
    return Shown(should_be="part.temperature + 10 > 70", came_out=text)
