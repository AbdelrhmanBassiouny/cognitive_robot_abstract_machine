"""
Rule trees written with EQL: exceptions, alternatives, several conclusions, rules that
use the conclusions of other rules, and which conditions lead to a conclusion.
"""

from __future__ import annotations

from typing_extensions import Any

from krrood.entity_query_language.factories import (
    a,
    add,
    alternative,
    deduced_variable,
    entity,
    inference,
    next_rule,
    refinement,
    variable,
    variable_from,
)
from krrood.entity_query_language.rdr.backward_inference import (
    get_conclusion_sufficient_conditions_from_a_rule_tree,
)

from showing import Shown
from workshop import Alarm, Machine, Part, make_workshop

# %% one tree


def _tree(*, parts: list[Part]) -> tuple[Any, Any]:
    """
    :param parts: The parts it is about.
    :return: A tree and its part: above 70 "cool it", except when checked "leave it";
        otherwise above 60 "watch it".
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
    return query, part


def _said(*, alarms: list[Alarm]) -> list[tuple[str, str]]:
    """
    :param alarms: Alarms.
    :return: The part and the text of each, in order.
    """
    return sorted((alarm.part.name, alarm.text) for alarm in alarms)


def _by_hand(*, parts: list[Part]) -> list[tuple[str, str]]:
    """
    :param parts: Parts.
    :return: What the tree should conclude, worked out in Python.
    """
    return sorted(
        (
            part.name,
            ("leave it" if part.checked else "cool it")
            if part.temperature > 70
            else "watch it",
        )
        for part in parts
        if part.temperature > 60
    )


def exception_and_alternative() -> Shown:
    """
    The tree against the same decision in Python.
    """
    _, parts = make_workshop(parts=30)
    query, _ = _tree(parts=parts)
    return Shown(should_be=_by_hand(parts=parts), came_out=_said(alarms=query.tolist()))


def several_conclusions_for_one_case() -> Shown:
    """
    Two rules that may both fire: hot, and heavy.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature > 80)
    with query:
        add(alarm, inference(Alarm)(part=part, text="hot"))
        with next_rule(part.weight > 6):
            add(alarm, inference(Alarm)(part=part, text="heavy"))
    return Shown(
        should_be=sorted(
            [(one.name, "hot") for one in parts if one.temperature > 80]
            + [(one.name, "heavy") for one in parts if one.weight > 6]
        ),
        came_out=_said(alarms=query.tolist()),
    )


def conclusion_with_a_condition_on_another_thing() -> Shown:
    """
    An alarm for a machine whose part is too hot: the rule looks at two things.
    """
    machines, parts = make_workshop(parts=30)
    part, machine = variable(Part, parts), variable(Machine, machines)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.made_by == machine, part.temperature > 80)
    with query:
        add(alarm, inference(Alarm)(part=part, text=machine.name))
    return Shown(
        should_be=sorted(
            (one.name, one.made_by.name) for one in parts if one.temperature > 80
        ),
        came_out=_said(alarms=query.tolist()),
    )


# %% changing or wrapping a query that has rules


def limit_after_the_rules() -> Shown:
    """
    The tree with a limit of thirty, more than there are answers, set after its rules
    were written.
    """
    _, parts = make_workshop(parts=30)
    query, _ = _tree(parts=parts)
    query.limit(n=30)
    return Shown(should_be=_by_hand(parts=parts), came_out=_said(alarms=query.tolist()))


def quantified_after_the_rules() -> Shown:
    """
    The tree with "a" put in front of it, as every other query is written.
    """
    _, parts = make_workshop(parts=30)
    query, _ = _tree(parts=parts)
    return Shown(
        should_be=_by_hand(parts=parts), came_out=_said(alarms=a(query).tolist())
    )


# %% rules that use conclusions of rules


def rule_over_the_conclusions_of_another() -> Shown:
    """
    First the tree makes alarms; a second rule picks the ones that say "watch it".
    """
    _, parts = make_workshop(parts=30)
    query, _ = _tree(parts=parts)
    alarm = variable_from(query)
    second = a(entity(alarm).where(alarm.text == "watch it"))
    return Shown(
        should_be=[pair for pair in _by_hand(parts=parts) if pair[1] == "watch it"],
        came_out=_said(alarms=second.tolist()),
    )


def rule_over_the_listed_conclusions_of_another() -> Shown:
    """
    The same with the first answers written into a list in between.
    """
    _, parts = make_workshop(parts=30)
    query, _ = _tree(parts=parts)
    alarm = variable(Alarm, query.tolist())
    second = a(entity(alarm).where(alarm.text == "watch it"))
    return Shown(
        should_be=[pair for pair in _by_hand(parts=parts) if pair[1] == "watch it"],
        came_out=_said(alarms=second.tolist()),
    )


def rule_that_feeds_itself_asked_until_nothing_is_new() -> Shown:
    """
    The same, asked again and again by a Python loop until no part is added.
    """
    _, parts = make_workshop(parts=5)
    part = variable(Part, parts)
    alarms = [Alarm(part=parts[0])]
    while True:
        earlier = variable(Alarm, list(alarms))
        rule = a(
            entity(inference(Alarm)(part=part)).where(
                part.made_by.age == earlier.part.made_by.age + 1
            )
        )
        known = {one.part.name for one in alarms}
        new = [one for one in rule.tolist() if one.part.name not in known]
        if not new:
            break
        alarms.extend(new)
    return Shown(
        should_be=[one.name for one in parts],
        came_out=sorted(one.part.name for one in alarms),
    )


def rule_that_feeds_itself() -> Shown:
    """
    An alarm for the part of the newest machine, and for the part of each machine one
    year older than one with an alarm: all five need the rule to use its own answers.
    """
    _, parts = make_workshop(parts=5)
    part = variable(Part, parts)
    earlier = variable(Alarm)
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.name == "part 0")
    with query:
        add(alarm, inference(Alarm)(part=part))
        with next_rule(part.made_by.age == earlier.part.made_by.age + 1):
            add(alarm, inference(Alarm)(part=part))
    return Shown(
        should_be=[one.name for one in parts],
        came_out=sorted({one.part.name for one in query.tolist()}),
    )


# %% from a conclusion back to its conditions


def what_leads_to_a_conclusion() -> Shown:
    """
    All ways to conclude "leave it", each tried on thirty parts.
    """
    part = variable(Part, [])
    base = part.temperature > 70
    with base:
        add(part.remark, "cool it")
        with refinement(part.checked):
            add(part.remark, "leave it")
    ways = get_conclusion_sufficient_conditions_from_a_rule_tree(base, "leave it")
    _, parts = make_workshop(parts=30)
    return Shown(
        should_be=[one.name for one in parts if one.temperature > 70 and one.checked],
        came_out=[
            one.name
            for one in parts
            if any(
                way.evaluate_against(shared_variable=part, case=one)
                for way in ways.sufficient_condition_sets
            )
        ],
    )


def two_hundred_alternatives() -> Shown:
    """
    Two hundred rules, each for one temperature; the last one fits.
    """
    amount = 200
    machine = Machine(name="one", limit=0.0, age=1)
    part = variable(
        Part,
        [
            Part(
                name="last",
                temperature=float(amount - 1),
                weight=1.0,
                checked=False,
                made_by=machine,
            )
        ],
    )
    alarm = deduced_variable(Alarm)
    query = entity(alarm).where(part.temperature == 0)
    with query:
        add(alarm, inference(Alarm)(part=part, text="0"))
        for number in range(1, amount):
            with alternative(part.temperature == number):
                add(alarm, inference(Alarm)(part=part, text=str(number)))
    return Shown(
        should_be=[str(amount - 1)], came_out=[one.text for one in query.tolist()]
    )
