"""
Why an answer came out or did not, and what an explanation remembers.
"""

from __future__ import annotations

from krrood.entity_query_language.evaluation import ConditionEvaluation
from krrood.entity_query_language.explanation.explanation import (
    InferenceExplanation,
    explain_inference,
)
from krrood.entity_query_language.factories import (
    a,
    add,
    alternative,
    and_,
    deduced_variable,
    entity,
    exists,
    for_all,
    get_false_statements,
    get_true_statements,
    inference,
    literal,
    not_,
    or_,
    variable,
)

from programs.asked_of_a_database import is_hot
from showing import Shown
from workshop import Alarm, Machine, Part, make_workshop

# %% why something is there


def _alarm_for(*, part: Part) -> Alarm:
    """
    :param part: A part.
    :return: The alarm a rule concludes for it.
    """
    one = variable(Part, [part])
    rule = a(
        entity(inference(Alarm)(part=one)).where(
            one.temperature > one.made_by.limit, not_(one.checked)
        )
    )
    return rule.first()


def _hot_part() -> Part:
    """
    :return: A part of 90 degrees, made by a machine whose limit is 60, not checked.
    """
    return Part(
        name="hot",
        temperature=90.0,
        weight=1.0,
        checked=False,
        made_by=Machine(name="old", limit=60.0, age=9),
    )


def why_a_conclusion_was_drawn() -> Shown:
    """
    The conditions that held, with the values they held for.
    """
    explanation = explain_inference(_alarm_for(part=_hot_part()))
    text = explanation.get_satisfied_conditions_as_string()
    return Shown(
        should_be=True,
        came_out=("90.0" in text and "60.0" in text and "checked" in text) or text,
    )


def why_a_selected_thing_came_out() -> Shown:
    """
    The same question for a thing that was found and not concluded.
    """
    part = _hot_part()
    one = variable(Part, [part])
    found = a(entity(one).where(one.temperature > 70)).first()
    return Shown(
        should_be="an explanation",
        came_out="an explanation" if explain_inference(found) else "nothing",
    )


def explanation_after_a_fact_changed() -> Shown:
    """
    The part cools down after the alarm.

    Does the explanation say that its reason no longer holds?
    """
    part = _hot_part()
    alarm = _alarm_for(part=part)
    part.temperature = 20.0
    text = explain_inference(alarm).get_satisfied_conditions_as_string()
    return Shown(
        should_be="the reason holds no more",
        came_out="still says 90.0" if "90.0" in text else text,
    )


def all_that_rests_on_a_fact() -> Shown:
    """
    Which conclusions rest on the temperature of this part?

    Asked of the stored explanations.
    """
    hot, cold = _hot_part(), _hot_part()
    cold.name = "other"
    alarms = [_alarm_for(part=hot), _alarm_for(part=cold)]
    resting = [
        alarm.part.name
        for alarm in alarms
        if any(
            hot in reason.bindings.values()
            for reason in explain_inference(
                alarm
            ).get_satisfied_conditions_and_their_bindings()
        )
    ]
    return Shown(should_be=["hot"], came_out=resting)


def conclusion_drawn_from_a_conclusion() -> Shown:
    """
    An alarm for a part, then a second alarm because of the first.

    Is the first reason reached from the second?
    """
    first = _alarm_for(part=_hot_part())
    one = variable(Alarm, [first])
    second = a(
        entity(inference(Alarm)(part=one.part, text="stop the machine")).where(
            one.text == "look at it"
        )
    ).first()
    reasons = explain_inference(second).get_satisfied_conditions_and_their_bindings()
    earlier = [
        value
        for reason in reasons
        for value in reason.bindings.values()
        if value is first
    ]
    return Shown(
        should_be="90.0 is in the first reason",
        came_out=(
            "90.0 is in the first reason"
            if earlier
            and "90.0"
            in explain_inference(earlier[0]).get_satisfied_conditions_as_string()
            else "not reached"
        ),
    )


def explanations_can_be_asked_about() -> Shown:
    """
    A query over the explanations themselves: those of alarms.
    """
    alarm = _alarm_for(part=_hot_part())
    explanation = variable(InferenceExplanation)
    found = a(entity(explanation).where(explanation.instance == alarm)).tolist()
    return Shown(should_be=1, came_out=len(found))


# %% why something is not there


def what_was_false() -> Shown:
    """
    Of three conditions, the two that do not hold for one part.
    """
    part = literal(_hot_part())
    false = get_false_statements(
        and_(part.temperature > 70, part.checked, part.weight > 5)
    )
    return Shown(should_be=2, came_out=len(false))


def what_was_true() -> Shown:
    """
    Of three conditions, the one that holds.
    """
    part = literal(_hot_part())
    true = get_true_statements(
        and_(part.temperature > 70, part.checked, part.weight > 5)
    )
    return Shown(should_be=1, came_out=len(true))


def which_one_breaks_a_for_all() -> Shown:
    """
    All parts must be below 85.

    Which part breaks it?
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    evaluation = ConditionEvaluation.from_condition(
        condition=for_all(part, part.temperature < 85), state=None
    )
    culprits = sorted(one.name for one in parts if one.temperature >= 85)
    told = repr(evaluation)
    return Shown(
        should_be=culprits,
        came_out=[name for name in culprits if f"'{name}'" in told]
        or [str(statement) for statement in evaluation.false_statements],
    )


def why_there_is_none() -> Shown:
    """
    No part is above 200.

    Is every part named with the condition it fails?
    """
    _, parts = make_workshop(parts=3)
    part = variable(Part, parts)
    evaluation = ConditionEvaluation.from_condition(
        condition=exists(part, and_(part.temperature > 200, part.weight > 0)),
        state=None,
    )
    told = repr(evaluation)
    return Shown(
        should_be=[one.name for one in parts],
        came_out=[one.name for one in parts if f"'{one.name}'" in told]
        or [str(statement) for statement in evaluation.false_statements],
    )


def why_not_from_a_query() -> Shown:
    """
    A part is missing from the answers of a query.

    Is there a call that says why?
    """
    part = _hot_part()
    one = variable(Part, [part])
    query = a(entity(one).where(one.temperature > 70, one.checked))
    false = get_false_statements(query._where_expression_.condition)
    return Shown(should_be=1, came_out=len(false))


# %% explanation of plain Python and of rules


def why_with_a_python_function() -> Shown:
    """
    An alarm because a Python function said so.

    Does the reason hold the temperature the function read?
    """
    one = variable(Part, [_hot_part()])
    alarm = a(entity(inference(Alarm)(part=one)).where(is_hot(part=one))).first()
    text = explain_inference(alarm).get_satisfied_conditions_as_string()
    return Shown(
        should_be="names the function and 90.0",
        came_out=(
            "names the function and 90.0"
            if "is_hot" in text.lower() and "90.0" in text
            else text
        ),
    )


def reasons_in_a_rule_tree() -> Shown:
    """
    Above 70 "hot", otherwise above 60 "warm".

    Is the reason of every "warm" one that is true of it?
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 70)
    with query:
        add(alarm, inference(Alarm)(part=part, text="hot"))
        with alternative(part.temperature > 60):
            add(alarm, inference(Alarm)(part=part, text="warm"))
    reasons = {
        one.part.name: explain_inference(one).get_satisfied_conditions_as_string()
        for one in query.tolist()
        if one.text == "warm"
    }
    return Shown(
        should_be=[],
        came_out=[name for name, reason in reasons.items() if "> 70" in reason],
        detail=reasons,
    )


def reason_of_an_or() -> Shown:
    """
    Hot or heavy: for a part that is only heavy, the reason is its weight.
    """
    heavy = _hot_part()
    heavy.temperature, heavy.weight = 20.0, 9.0
    part = variable(Part, [_hot_part(), heavy])
    alarms = a(
        entity(inference(Alarm)(part=part)).where(
            or_(part.temperature > 70, part.weight > 6)
        )
    ).tolist()
    reasons = [
        explain_inference(alarm).get_satisfied_conditions_as_string()
        for alarm in alarms
    ]
    return Shown(
        should_be=[(True, False), (False, True)],
        came_out=[("90.0" in reason, "9.0) > 6" in reason) for reason in reasons],
        detail=reasons,
    )
