"""
What a call of plain Python loses, and what comes back when the same thing is written as a
function that returns an EQL condition.
"""

from __future__ import annotations

from krrood.entity_query_language.factories import (
    ConditionType,
    a,
    and_,
    entity,
    get_false_statements,
    inference,
    literal,
    probability_of,
    variable,
)
from krrood.entity_query_language.explanation.explanation import explain_inference
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression
from krrood.parametrization.random_events_translator import (
    WhereExpressionToRandomEventTranslator,
)
from krrood.planning.state import State

from programs.asked_of_a_database import is_hot
from programs.asked_of_a_probability_model import _model
from showing import Shown, names_of
from stored_workshop import StoredWorkshop
from workshop import Alarm, Part, make_workshop


def is_hot_as_a_condition(*, part: Part) -> ConditionType:
    """
    The same as :func:`programs.asked_of_a_database.is_hot`, written so that EQL can look
    into it.

    :param part: A part, or a variable for one.
    :return: The condition that it is above 70 degrees.
    """
    return part.temperature > 70


# %% what comes back


def same_answers() -> Shown:
    """
    Both ways to say it give the same parts.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    return Shown(
        should_be=names_of(a(entity(part).where(is_hot(part=part))).tolist()),
        came_out=names_of(
            a(entity(part).where(is_hot_as_a_condition(part=part))).tolist()
        ),
    )


def in_a_database() -> Shown:
    """
    Asked of the database.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    return Shown(
        should_be=names_of(one for one in parts if one.temperature > 70),
        came_out=names_of(
            StoredWorkshop(parts=parts).answer(
                query=a(entity(part).where(is_hot_as_a_condition(part=part)))
            )
        ),
    )


def how_likely() -> Shown:
    """
    Asked of a model in which every temperature from 0 to 100 is equally likely.
    """
    part = variable(Part)
    query = probability_of(is_hot_as_a_condition(part=part))
    return Shown(should_be=0.3, came_out=round(query.first(backend=_model()), 6))


def in_words() -> Shown:
    """
    Said in English.
    """
    part = variable(Part)
    sentence = verbalize_expression(
        a(entity(part).where(is_hot_as_a_condition(part=part)))
    )
    return Shown(should_be=True, came_out="70" in sentence, detail=sentence)


def why() -> Shown:
    """
    The reason of an alarm names the temperature.
    """
    _, parts = make_workshop(parts=3)
    part = variable(Part, parts)
    alarm = a(
        entity(inference(Alarm)(part=part)).where(is_hot_as_a_condition(part=part))
    ).first()
    text = explain_inference(alarm).get_satisfied_conditions_as_string()
    return Shown(should_be=True, came_out="temperature" in text, detail=text)


def why_not() -> Shown:
    """
    What was false for a part that is not hot.
    """
    _, parts = make_workshop(parts=1)
    [false] = get_false_statements(is_hot_as_a_condition(part=literal(parts[0])))
    return Shown(should_be=70, came_out=false.right._value_)


def what_if() -> Shown:
    """
    Asked with another temperature of part 0 than the real one.
    """
    _, parts = make_workshop(parts=3)
    state = State().add_facts(literal(parts[0]).temperature == 95.0)
    part = variable(Part, parts)
    return Shown(
        should_be=["part 0", "part 1"],
        came_out=names_of(
            a(entity(part).where(is_hot_as_a_condition(part=part))).tolist(state=state)
        ),
    )


def compared_with_another_condition() -> Shown:
    """
    Nothing is both hot and below 60.
    """
    part = variable(Part)
    both = and_(is_hot_as_a_condition(part=part), part.temperature < 60)
    return Shown(
        should_be=True,
        came_out=WhereExpressionToRandomEventTranslator(conditions_root=both)
        .translate()
        .is_empty(),
    )


# %% Python's own words between two conditions


def two_limits_in_one_comparison() -> Shown:
    """
    "50 < temperature < 70" is good Python; in EQL the first half is dropped.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    return Shown(
        should_be=names_of(one for one in parts if 50 < one.temperature < 70),
        came_out=names_of(a(entity(part).where(50 < part.temperature < 70)).tolist()),
    )
