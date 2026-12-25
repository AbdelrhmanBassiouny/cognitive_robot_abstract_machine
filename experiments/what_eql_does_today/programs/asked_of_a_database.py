"""
The same question in memory and in a database: which parts of the language translate.

Each program compares the two answers.
"""

from __future__ import annotations

from collections.abc import Callable

from typing_extensions import Any

from krrood.entity_query_language.factories import (
    a,
    and_,
    average,
    contains,
    count,
    entity,
    exists,
    for_all,
    implies,
    in_,
    inference,
    max as largest,
    not_,
    or_,
    set_of,
    variable,
    variable_from,
)
from krrood.entity_query_language.predicate import symbolic_function

from showing import Shown
from stored_workshop import StoredWorkshop
from workshop import Alarm, Machine, Part, make_workshop

# %% comparing the two answers


def _both(*, question: Callable[[list[Machine], list[Part]], Any]) -> Shown:
    """
    :param question: Makes the query, given the machines and the parts.
    :return: The answer in memory as what should be, that of the database as what came
        out.
    """
    machines, parts = make_workshop(parts=30)
    stored = StoredWorkshop(parts=parts)
    return Shown(
        should_be=_readable(answers=question(machines, parts).tolist()),
        came_out=_readable(
            answers=stored.answer(query=question(machines, parts)),
        ),
    )


def _readable(*, answers: list[Any]) -> list[str]:
    """
    :param answers: Things with a name, plain values, or rows of them.
    :return: Each as text, in the order of the alphabet.
    """
    return sorted(_text(answer=answer) for answer in answers)


def _text(*, answer: Any) -> str:
    """
    :param answer: A part, a machine, a row or a plain value.
    :return: It as text that is the same for an object and its stored form.
    """
    if hasattr(answer, "values") and callable(answer.values):
        return " | ".join(_text(answer=value) for value in answer.values())
    if isinstance(answer, float):
        return str(round(answer, 6))
    return answer.name if hasattr(answer, "name") else str(answer)


# %% conditions


def comparison() -> Shown:
    """
    Parts hotter than 70.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(part.temperature > 70))

    return _both(question=question)


def attribute_of_an_attribute() -> Shown:
    """
    Parts hotter than their machine's limit.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(part.temperature > part.made_by.limit))

    return _both(question=question)


def and_or_not() -> Shown:
    """
    Hot parts nobody checked, or very heavy ones.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(
            entity(part).where(
                or_(
                    and_(part.temperature > 70, not_(part.checked)),
                    part.weight >= 7,
                )
            )
        )

    return _both(question=question)


def implication_as_a_condition() -> Shown:
    """
    Parts that are checked if they are hot.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(implies(part.temperature > 70, part.checked)))

    return _both(question=question)


def sum_in_a_condition() -> Shown:
    """
    Parts within ten degrees of the limit.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(part.temperature + 10 > part.made_by.limit))

    return _both(question=question)


def equal_to_nothing() -> Shown:
    """
    Parts nobody wrote a remark about.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(part.remark == None))  # noqa: E711

    return _both(question=question)


def written_something() -> Shown:
    """
    Parts somebody wrote a remark about.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(part.remark != None))  # noqa: E711

    return _both(question=question)


def text_in_text() -> Shown:
    """
    Parts with a 2 in the name.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(contains(part.name, "2")))

    return _both(question=question)


def text_with_a_percent_sign() -> Shown:
    """
    Parts with a percent sign in the name: there are none, but % is a joker in SQL.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(contains(part.name, "%")))

    return _both(question=question)


def one_of_a_list() -> Shown:
    """
    Parts whose weight is 2 or 4.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(in_(part.weight, [2.0, 4.0])))

    return _both(question=question)


# %% several things at once


def two_things_side_by_side() -> Shown:
    """
    Pairs of a part and a machine older than 2 that made it.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        machine = variable(Machine, machines)
        return a(
            set_of(part, machine).where(part.made_by == machine, machine.age > 2),
        )

    return _both(question=question)


def two_things_of_one_kind() -> Shown:
    """
    Pairs of parts of the same machine, the first hotter and heavier.
    """

    def question(machines, parts):
        first, second = variable(Part, parts), variable(Part, parts)
        return a(
            set_of(first, second).where(
                first.made_by == second.made_by,
                first.temperature > second.temperature,
                first.weight > second.weight,
            )
        )

    return _both(question=question)


def there_is_one() -> Shown:
    """
    Machines that made a part hotter than 80.
    """

    def question(machines, parts):
        machine = variable(Machine, machines)
        part = variable(Part, parts)
        return a(
            entity(machine).where(
                exists(part, and_(part.made_by == machine, part.temperature > 80))
            )
        )

    return _both(question=question)


def there_is_none() -> Shown:
    """
    Machines that made no part hotter than 80.
    """

    def question(machines, parts):
        machine = variable(Machine, machines)
        part = variable(Part, parts)
        return a(
            entity(machine).where(
                not_(exists(part, and_(part.made_by == machine, part.temperature > 80)))
            )
        )

    return _both(question=question)


def for_every_one() -> Shown:
    """
    Machines whose parts are all below 85.
    """

    def question(machines, parts):
        machine = variable(Machine, machines)
        part = variable(Part, parts)
        return a(
            entity(machine).where(
                for_all(part, or_(part.made_by != machine, part.temperature < 85))
            )
        )

    return _both(question=question)


def there_is_another_of_the_same_kind() -> Shown:
    """
    Parts for which a hotter part of the same machine exists.
    """

    def question(machines, parts):
        part, hotter = variable(Part, parts), variable(Part, parts)
        return a(
            entity(part).where(
                exists(
                    hotter,
                    and_(
                        hotter.made_by == part.made_by,
                        hotter.temperature > part.temperature,
                    ),
                )
            )
        )

    return _both(question=question)


def there_is_one_with_another_inside() -> Shown:
    """
    Machines with a hot part, if there is a machine older than 100: there is none.
    """

    def question(machines, parts):
        machine, part = variable(Machine, machines), variable(Part, parts)
        ancient = variable(Machine, machines)
        return a(
            entity(machine).where(
                exists(
                    part,
                    and_(
                        part.made_by == machine,
                        part.temperature > 80,
                        exists(ancient, ancient.age > 100),
                    ),
                )
            )
        )

    return _both(question=question)


def there_is_one_inside_another() -> Shown:
    """
    Machines that made a hot part that is not the hottest of its machine.
    """

    def question(machines, parts):
        machine = variable(Machine, machines)
        part = variable(Part, parts)
        other = variable(Part, parts)
        return a(
            entity(machine).where(
                exists(
                    part,
                    and_(
                        part.made_by == machine,
                        part.temperature > 80,
                        exists(
                            other,
                            and_(
                                other.made_by == machine,
                                other.temperature > part.temperature,
                            ),
                        ),
                    ),
                )
            )
        )

    return _both(question=question)


# %% counting and ordering


def count_of_all() -> Shown:
    """
    How many parts are hotter than 70.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(count(part)).where(part.temperature > 70))

    return _both(question=question)


def average_for_each() -> Shown:
    """
    The average temperature of the parts of each machine.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(
            set_of(part.made_by.name, average(part.temperature)).grouped_by(
                part.made_by.name
            )
        )

    return _both(question=question)


def groups_with_a_condition() -> Shown:
    """
    Machines whose hottest part is above 85.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        hottest = largest(part.temperature)
        return a(
            set_of(part.made_by.name, hottest)
            .grouped_by(part.made_by.name)
            .having(hottest > 85)
        )

    return _both(question=question)


def the_three_hottest() -> Shown:
    """
    The three hottest parts, by name where two are equal.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(
            entity(part)
            .ordered_by(variable=part.temperature, descending=True)
            .limit(n=3)
        )

    return _both(question=question)


def each_only_once() -> Shown:
    """
    The weights that occur.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part.weight).distinct())

    return _both(question=question)


def a_query_inside_a_query() -> Shown:
    """
    Machines among those the first query finds, older than 1.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        makers = entity(part.made_by).where(part.temperature > 80).distinct()
        machine = variable_from(makers)
        return a(entity(machine).where(machine.age > 1))

    return _both(question=question)


# %% plain Python and conclusions


@symbolic_function
def is_hot(part: Part) -> bool:
    """
    :param part: A part.
    :return: Whether it is above 70, worked out by plain Python.
    """
    return part.temperature > 70


def python_function() -> Shown:
    """
    Hot parts, where a Python function says what hot is.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(is_hot(part=part)))

    return _both(question=question)


def python_property() -> Shown:
    """
    Parts too hot for their machine, where a property says so.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        return a(entity(part).where(part.too_hot))

    return _both(question=question)


def conclusion() -> Shown:
    """
    An alarm for every part hotter than 80: the database has to make new things.
    """

    def question(machines, parts):
        part = variable(Part, parts)
        alarm = inference(Alarm)(part=part)
        return a(entity(alarm.part.name).where(part.temperature > 80))

    return _both(question=question)


def only_what_is_in_the_list() -> Shown:
    """
    The query names three parts as its domain; the database holds thirty.
    """

    def question(machines, parts):
        part = variable(Part, parts[:3])
        return a(entity(part).where(part.temperature > 30))

    return _both(question=question)
