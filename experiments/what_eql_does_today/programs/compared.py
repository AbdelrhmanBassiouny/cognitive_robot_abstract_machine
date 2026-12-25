"""
Two conditions compared without any case: do they exclude each other, does one follow
from the other, do they mean the same.

EQL has no function for this. The programs use the part that turns a condition into the
set of values it allows, which was made for probability models.
"""

from __future__ import annotations

from collections.abc import Callable

from typing_extensions import Any

from krrood.entity_query_language.factories import (
    and_,
    exists,
    for_all,
    in_,
    not_,
    or_,
    variable,
)
from krrood.parametrization.random_events_translator import (
    WhereExpressionToRandomEventTranslator,
)

from programs.asked_of_a_database import is_hot
from showing import Shown
from workshop import Machine, Part

# %% three questions, each one about an empty set


def _can_hold(*, condition: Any) -> bool:
    """
    :param condition: A condition.
    :return: Whether some values make it true.
    """
    return (
        not WhereExpressionToRandomEventTranslator(conditions_root=condition)
        .translate()
        .is_empty()
    )


def _exclude_each_other(*, conditions: Callable[[Part], tuple[Any, Any]]) -> bool:
    """
    :param conditions: Makes two conditions about one part.
    :return: Whether no part can fulfil both.
    """
    first, second = conditions(variable(Part))
    return not _can_hold(condition=and_(first, second))


def _follows(*, conditions: Callable[[Part], tuple[Any, Any]]) -> bool:
    """
    :param conditions: Makes two conditions about one part.
    :return: Whether every part that fulfils the first fulfils the second.
    """
    first, second = conditions(variable(Part))
    return not _can_hold(condition=and_(first, not_(second)))


# %% what works


def two_ranges_exclude_each_other() -> Shown:
    """
    Above 70 and below 60.
    """
    return Shown(
        should_be=(True, False),
        came_out=(
            _exclude_each_other(
                conditions=lambda part: (part.temperature > 70, part.temperature < 60)
            ),
            _exclude_each_other(
                conditions=lambda part: (part.temperature > 50, part.temperature < 60)
            ),
        ),
    )


def one_follows_from_the_other() -> Shown:
    """
    Above 80 and checked, so above 70; but not the other way round.
    """
    return Shown(
        should_be=(True, False),
        came_out=(
            _follows(
                conditions=lambda part: (
                    and_(part.temperature > 80, part.checked == True),  # noqa: E712
                    part.temperature > 70,
                )
            ),
            _follows(
                conditions=lambda part: (
                    part.temperature > 70,
                    and_(part.temperature > 80, part.checked == True),  # noqa: E712
                )
            ),
        ),
    )


def two_ways_to_say_the_same() -> Shown:
    """
    Not (hot or light), and neither hot nor light.
    """
    return Shown(
        should_be=(True, True),
        came_out=(
            _follows(
                conditions=lambda part: (
                    not_(or_(part.temperature > 70, part.weight < 3)),
                    and_(part.temperature <= 70, part.weight >= 3),
                )
            ),
            _follows(
                conditions=lambda part: (
                    and_(part.temperature <= 70, part.weight >= 3),
                    not_(or_(part.temperature > 70, part.weight < 3)),
                )
            ),
        ),
    )


def simplified() -> Shown:
    """
    Above 70 and above 80 and not above 90 is one range.
    """
    part = variable(Part)
    event = WhereExpressionToRandomEventTranslator(
        conditions_root=and_(
            part.temperature > 70, part.temperature > 80, not_(part.temperature > 90)
        )
    ).translate()
    ranges = [str(values) for simple in event.simple_sets for values in simple.values()]
    return Shown(should_be=["(80.0, 90.0]"], came_out=ranges)


# %% where it ends


def truth_value_named_alone() -> Shown:
    """
    Checked, written as it is usually written, and not checked.
    """
    return Shown(
        should_be=True,
        came_out=_exclude_each_other(
            conditions=lambda part: (part.checked, not_(part.checked))
        ),
    )


def two_texts() -> Shown:
    """
    Named left, and named right.
    """
    return Shown(
        should_be=True,
        came_out=_exclude_each_other(
            conditions=lambda part: (part.name == "left", part.name == "right")
        ),
    )


def a_choice_of_a_list() -> Shown:
    """
    Weight 1 or 2, and weight above 5.
    """
    return Shown(
        should_be=True,
        came_out=_exclude_each_other(
            conditions=lambda part: (in_(part.weight, [1.0, 2.0]), part.weight > 5)
        ),
    )


def two_attributes_compared() -> Shown:
    """
    Hotter than the machine's limit, and not hotter than it.
    """
    return Shown(
        should_be=True,
        came_out=_exclude_each_other(
            conditions=lambda part: (
                part.temperature > part.made_by.limit,
                part.temperature <= part.made_by.limit,
            )
        ),
    )


def for_all_against_there_is_one() -> Shown:
    """
    All parts are below 70, and there is one above 80.
    """
    part, other = variable(Part), variable(Part)
    return Shown(
        should_be=False,
        came_out=_can_hold(
            condition=and_(
                for_all(part, part.temperature < 70),
                exists(other, other.temperature > 80),
            )
        ),
    )


def two_things_of_one_kind() -> Shown:
    """
    One machine is older than 5 and another is younger than 3: this can be.
    """
    old, young = variable(Machine), variable(Machine)
    return Shown(
        should_be=True, came_out=_can_hold(condition=and_(old.age > 5, young.age < 3))
    )


def python_function() -> Shown:
    """
    Hot as a Python function says, and below 60.
    """
    return Shown(
        should_be=True,
        came_out=_exclude_each_other(
            conditions=lambda part: (is_hot(part=part), part.temperature < 60)
        ),
    )
