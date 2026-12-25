"""
How long each kind of use takes at a small and at a large size.

python speed.py > speed.json
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from time import perf_counter

from krrood.entity_query_language.explanation.explanation import explain_inference
from krrood.entity_query_language.factories import (
    a,
    add,
    alternative,
    and_,
    count,
    deduced_variable,
    entity,
    get_false_statements,
    inference,
    literal,
    or_,
    probability_of,
    set_of,
    variable,
)
from krrood.entity_query_language.verbalization.pipeline import verbalize_expression
from krrood.parametrization.random_events_translator import (
    WhereExpressionToRandomEventTranslator,
)
from krrood.planning.state import State
from typing_extensions import Any

from programs.asked_of_a_probability_model import _model
from stored_workshop import StoredWorkshop
from workshop import Alarm, Machine, Part, make_workshop

# %% one measurement


@dataclass(kw_only=True)
class Measured:
    """
    The same work done with EQL and in the usual way.
    """

    with_eql: Callable[[], Any]
    """
    The work with EQL.
    """

    usual: Callable[[], Any] | None = None
    """
    The work in plain Python, ``None`` where there is nothing to compare with.
    """

    def seconds(self, *, repeats: int = 5) -> dict[str, float | None]:
        """
        :param repeats: How often to measure.
        :return: The middle of the times of each way.
        """
        return {
            name: None if way is None else _time_of(way=way, repeats=repeats)
            for name, way in (("EQL", self.with_eql), ("plain Python", self.usual))
        }


def _time_of(*, way: Callable[[], Any], repeats: int) -> float:
    """
    :param way: Some work.
    :param repeats: How often to do it; work of over two seconds is done once.
    :return: The middle of the times, in seconds.
    """
    times = []
    for _ in range(repeats):
        begun = perf_counter()
        way()
        times.append(perf_counter() - begun)
        if times[-1] > 2:
            break
    return float(f"{median(times):.3g}")


# %% what is measured, each for a size


def conditions_in_memory(size: int) -> Measured:
    """
    Two conditions over many parts.
    """
    _, parts = make_workshop(parts=size)

    def ask() -> Any:
        part = variable(Part, parts)
        return a(
            entity(part).where(part.temperature > part.made_by.limit, part.weight > 3)
        ).tolist()

    return Measured(
        with_eql=ask,
        usual=lambda: [
            one
            for one in parts
            if one.temperature > one.made_by.limit and one.weight > 3
        ],
    )


def two_things_matched(size: int) -> Measured:
    """
    Every part that is too hot for its machine, found by joining parts and machines.
    """
    machines, parts = make_workshop(parts=size, machines=20)

    def ask() -> Any:
        part, machine = variable(Part, parts), variable(Machine, machines)
        return a(
            set_of(part, machine).where(
                part.made_by == machine, part.temperature > machine.limit
            )
        ).tolist()

    return Measured(
        with_eql=ask,
        usual=lambda: [
            (one, machine)
            for one in parts
            for machine in machines
            if one.made_by is machine and one.temperature > machine.limit
        ],
    )


def asked_of_the_database(size: int) -> Measured:
    """
    The two conditions, asked of a database in memory; the usual way is a loop over the
    parts themselves, without a database.
    """
    _, parts = make_workshop(parts=size)
    stored = StoredWorkshop(parts=parts)

    def ask() -> Any:
        part = variable(Part, parts[:1])
        return stored.answer(
            query=a(
                entity(part).where(
                    part.temperature > part.made_by.limit, part.weight > 3
                )
            )
        )

    return Measured(
        with_eql=ask,
        usual=lambda: [
            one
            for one in parts
            if one.temperature > one.made_by.limit and one.weight > 3
        ],
    )


def _ranges(*, part: Any, size: int) -> list[Any]:
    """
    :param part: A variable for a part.
    :param size: How many.
    :return: Conditions that each allow a range of temperature and a range of weight.
    """
    return [
        and_(
            part.temperature > 100 * number / size,
            part.temperature < 100 * (number + 1) / size,
            part.weight > 10 * number / size,
        )
        for number in range(size)
    ]


def probability(size: int) -> Measured:
    """
    How likely one of several ranges is, joined with "or".
    """

    def ask() -> Any:
        part = variable(Part)
        return probability_of(or_(*_ranges(part=part, size=size))).first(
            backend=_model()
        )

    return Measured(with_eql=ask)


def compared(size: int) -> Measured:
    """
    Whether one of several ranges, joined with "or", can hold together with another one.
    """

    def ask() -> Any:
        part = variable(Part)
        return (
            WhereExpressionToRandomEventTranslator(
                conditions_root=and_(
                    or_(*_ranges(part=part, size=size)), part.weight < 5
                )
            )
            .translate()
            .is_empty()
        )

    return Measured(with_eql=ask)


def _long_condition(*, part: Any, size: int) -> Any:
    """
    :param part: A part or a variable for one.
    :param size: How many comparisons.
    :return: That many comparisons joined with "and", of which only the last is false.
    """
    return and_(
        *[part.temperature > number for number in range(size - 1)],
        part.temperature > 1000,
    )


def why_not(size: int) -> Measured:
    """
    The one false condition among many.
    """
    _, parts = make_workshop(parts=1)
    parts[0].temperature = 999.0
    return Measured(
        with_eql=lambda: get_false_statements(
            _long_condition(part=literal(parts[0]), size=size)
        ),
        usual=lambda: [
            limit
            for limit in [*range(size - 1), 1000]
            if not parts[0].temperature > limit
        ],
    )


def in_words(size: int) -> Measured:
    """
    Many conditions about one part, in English.
    """
    return Measured(
        with_eql=lambda: verbalize_expression(
            a(
                entity(part := variable(Part)).where(
                    _long_condition(part=part, size=size)
                )
            )
        )
    )


def conclusions_with_reasons(size: int) -> Measured:
    """
    An alarm for every hot part, each of which can be asked for its reason.
    """
    _, parts = make_workshop(parts=size)

    def ask() -> Any:
        part = variable(Part, parts)
        alarms = a(
            entity(inference(Alarm)(part=part)).where(part.temperature > 70)
        ).tolist()
        return [
            explain_inference(one).get_satisfied_conditions_as_string()
            for one in alarms
        ]

    return Measured(
        with_eql=ask,
        usual=lambda: [
            (Alarm(part=one), f"{one.temperature} > 70")
            for one in parts
            if one.temperature > 70
        ],
    )


def many_alternatives(size: int) -> Measured:
    """
    A tree of many alternatives, of which the last one fits, written and asked once.
    """
    machine = Machine(name="one", limit=0.0, age=1)
    last = Part(
        name="last",
        temperature=float(size - 1),
        weight=1.0,
        checked=False,
        made_by=machine,
    )

    def ask() -> Any:
        part, alarm = variable(Part, [last]), deduced_variable(Alarm)
        query = entity(alarm).where(part.temperature == 0)
        with query:
            add(alarm, inference(Alarm)(part=part, text="0"))
            for number in range(1, size):
                with alternative(part.temperature == number):
                    add(alarm, inference(Alarm)(part=part, text=str(number)))
        return query.tolist()

    return Measured(
        with_eql=ask,
        usual=lambda: next(
            Alarm(part=last, text=str(number))
            for number in range(size)
            if last.temperature == number
        ),
    )


def what_if(size: int) -> Measured:
    """
    One fact replaced, then two conditions over many parts.
    """
    _, parts = make_workshop(parts=size)

    def ask() -> Any:
        state = State().add_facts(literal(parts[0]).temperature == 95.0)
        part = variable(Part, parts)
        return a(entity(part).where(part.temperature > 70)).tolist(state=state)

    return Measured(
        with_eql=ask,
        usual=lambda: [
            one
            for number, one in enumerate(parts)
            if (95.0 if number == 0 else one.temperature) > 70
        ],
    )


def counted(size: int) -> Measured:
    """
    How many parts each machine made.
    """
    _, parts = make_workshop(parts=size)

    def ask() -> Any:
        part = variable(Part, parts)
        return a(set_of(part.made_by, count(part)).grouped_by(part.made_by)).tolist()

    def by_hand() -> Any:
        found: dict[Machine, int] = {}
        for one in parts:
            found[one.made_by] = found.get(one.made_by, 0) + 1
        return found

    return Measured(with_eql=ask, usual=by_hand)


def sizes() -> dict[Callable[[int], Measured], tuple[int, int, int]]:
    """
    :return: For each measurement a small, a middle and a large size.
    """
    return {
        conditions_in_memory: (100, 10_000, 100_000),
        two_things_matched: (100, 1_000, 10_000),
        counted: (100, 10_000, 100_000),
        asked_of_the_database: (100, 10_000, 50_000),
        probability: (1, 10, 40),
        compared: (1, 10, 40),
        why_not: (3, 30, 200),
        in_words: (3, 30, 200),
        conclusions_with_reasons: (100, 1_000, 10_000),
        many_alternatives: (10, 200, 1_000),
        what_if: (100, 10_000, 100_000),
    }


def main() -> None:
    """
    Measures each size in a process of its own and writes the times.
    """
    if len(sys.argv) == 3:
        named = {measure.__name__: measure for measure in sizes()}
        made = named[sys.argv[1]](int(sys.argv[2]))
        print(json.dumps(made.seconds()))
        return
    found: dict[str, dict[str, Any]] = {}
    for measure, chosen in sizes().items():
        name = measure.__name__
        for size in chosen:
            command = [
                sys.executable,
                "-W",
                "ignore",
                str(Path(__file__).resolve()),
                name,
                str(size),
            ]
            try:
                done = subprocess.run(
                    command, capture_output=True, text=True, timeout=120
                )
            except subprocess.TimeoutExpired:
                outcome: Any = "more than 120 seconds"
            else:
                lines = (done.stderr if done.returncode else done.stdout).splitlines()
                outcome = lines[-1] if done.returncode else json.loads(lines[-1])
            found.setdefault(name, {})[str(size)] = outcome
            print(name, size, outcome, file=sys.stderr)
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main()
