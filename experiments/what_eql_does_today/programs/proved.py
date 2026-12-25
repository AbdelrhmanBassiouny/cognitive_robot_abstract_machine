"""
What can be shown for every possible case and not only for the stored ones.

EQL has no function for these questions. The programs put two existing parts together: the
way back from a conclusion to its conditions, and the part that turns a condition into the
set of values it allows.
"""

from __future__ import annotations

from typing_extensions import Any

from krrood.entity_query_language.factories import (
    a,
    add,
    alternative,
    and_,
    entity,
    inference,
    not_,
    or_,
    refinement,
    variable,
)
from krrood.entity_query_language.rdr.backward_inference import (
    get_conclusion_sufficient_conditions_from_a_rule_tree,
)
from krrood.parametrization.random_events_translator import (
    WhereExpressionToRandomEventTranslator,
)

from showing import Shown
from workshop import Alarm, Part, make_workshop

# %% the set of values a rule tree is about


def _tree(*, last_limit: float) -> tuple[Any, Any]:
    """
    :param last_limit: Where the last rule starts.
    :return: The first condition of a tree and its part: above 70 "cool it", except when
        heavier than 5 "scrap it"; otherwise up to *last_limit* "leave it".
    """
    part = variable(Part, [])
    base = part.temperature > 70
    with base:
        add(part.remark, "cool it")
        with refinement(part.weight > 5):
            add(part.remark, "scrap it")
        with alternative(part.temperature <= last_limit):
            add(part.remark, "leave it")
    return base, part


def _allowed(*, condition: Any) -> Any:
    """
    :param condition: A condition.
    :return: The set of values it allows.
    """
    return WhereExpressionToRandomEventTranslator(conditions_root=condition).translate()


def _leads_to(*, base: Any, conclusion: str) -> Any:
    """
    :param base: The first condition of a tree.
    :param conclusion: What the tree may say.
    :return: One condition that holds exactly when the tree says it.
    """
    ways = [
        and_(
            *[
                not_(guard.original_expression)
                if guard.negated
                else guard.original_expression
                for guard in way.conditions
            ]
        )
        if len(way.conditions) > 1
        else way.conditions[0].original_expression
        for way in get_conclusion_sufficient_conditions_from_a_rule_tree(
            base, conclusion
        ).sufficient_condition_sets
    ]
    return ways[0] if len(ways) == 1 else or_(*ways)


# %% questions about all cases


def no_case_is_left_without_an_answer() -> Shown:
    """
    One tree answers every part, the other forgets those between 60 and 70 degrees.
    """
    forgotten = []
    for last_limit in (70, 60):
        base, _ = _tree(last_limit=last_limit)
        answered = or_(
            *[
                _leads_to(base=base, conclusion=text)
                for text in ("cool it", "scrap it", "leave it")
            ]
        )
        forgotten.append(_allowed(condition=not_(answered)))
    return Shown(
        should_be=(True, False),
        came_out=tuple(event.is_empty() for event in forgotten),
        detail=str(forgotten[1]),
    )


def no_case_gets_two_answers() -> Shown:
    """
    "Cool it" and "scrap it" never hold for the same part.
    """
    base, _ = _tree(last_limit=70)
    return Shown(
        should_be=True,
        came_out=_allowed(
            condition=and_(
                _leads_to(base=base, conclusion="cool it"),
                _leads_to(base=base, conclusion="scrap it"),
            )
        ).is_empty(),
    )


def a_rule_that_can_never_be_used() -> Shown:
    """
    An alternative above 80 after a rule above 70 never gets a part.
    """
    part = variable(Part, [])
    base = part.temperature > 70
    with base:
        add(part.remark, "cool it")
        with alternative(part.temperature > 80):
            add(part.remark, "never")
    return Shown(
        should_be=True,
        came_out=_allowed(
            condition=_leads_to(base=base, conclusion="never")
        ).is_empty(),
    )


def what_a_change_of_the_rules_changes() -> Shown:
    """
    The limit goes from 70 to 60: which parts get another answer, among all possible ones.
    """
    part = variable(Part, [])
    before, after = part.temperature > 70, part.temperature > 60
    changed = _allowed(
        condition=or_(and_(before, not_(after)), and_(after, not_(before)))
    )
    return Shown(
        should_be=["(60.0, 70.0]"],
        came_out=[
            str(value)
            for simple in changed.simple_sets
            for name, value in simple.items()
            if name.name == "Part.temperature"
        ],
    )


def every_step_ends_in_a_safe_state() -> Shown:
    """
    A loop that cools by 10 degrees while a part is above 70: is it below 71 at the end,
    whatever it was at the start? This needs arithmetic in the condition.
    """
    part = variable(Part, [])
    unsafe = and_(part.temperature > 70, part.temperature <= 80)
    still_unsafe = and_(unsafe, part.temperature - 10 > 70)
    return Shown(should_be=True, came_out=_allowed(condition=still_unsafe).is_empty())


def a_wrong_rule_found_without_a_stored_case() -> Shown:
    """
    Two versions of a rule agree on thirty stored parts and still differ.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    answers = [
        sorted(
            alarm.part.name
            for alarm in a(
                entity(inference(Alarm)(part=part)).where(part.temperature > limit)
            ).tolist()
        )
        for limit in (70.0, 70.5)
    ]
    free = variable(Part, [])
    difference = _allowed(
        condition=and_(free.temperature > 70.0, not_(free.temperature > 70.5))
    )
    return Shown(
        should_be=("same on the stored parts", False),
        came_out=(
            "same on the stored parts" if answers[0] == answers[1] else "differ",
            difference.is_empty(),
        ),
    )
