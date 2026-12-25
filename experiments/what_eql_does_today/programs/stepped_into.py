"""
Watching an evaluation, stopping it, and giving it other facts than the real ones.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import Any

from krrood.entity_query_language.evaluation_context import EvaluationContext
from krrood.entity_query_language.factories import (
    a,
    and_,
    entity,
    evaluate_condition,
    literal,
    variable,
)
from krrood.entity_query_language.ground_term import (
    AttributeTerm,
    GroundTerm,
    LiveTermReader,
    TermValue,
)
from krrood.planning.state import State

from programs.asked_of_a_database import is_hot
from comparison_counter import ComparisonCounter
from showing import Shown, names_of
from workshop import Part, make_workshop

# %% watching


def watch_every_comparison() -> Shown:
    """
    An observer sees one comparison for each of ten parts.
    """
    _, parts = make_workshop(parts=10)
    part = variable(Part, parts)
    query = entity(part).where(part.temperature > 70)
    query.build()
    counter = ComparisonCounter()
    list(
        query._evaluate_in_new_context_(
            evaluation_context=EvaluationContext(observers=[counter])
        )
    )
    return Shown(should_be=10, came_out=counter.counted)


@dataclass(kw_only=True)
class ReadFacts(LiveTermReader):
    """
    Reads the live values and writes down which ones were asked for.
    """

    read: list[str] = field(default_factory=list)
    """
    The attributes read, as "thing.attribute".
    """

    def value_of_term(self, *, term: GroundTerm) -> TermValue | None:
        """
        Notes the term before reading it as :meth:`LiveTermReader.value_of_term` does.
        """
        if isinstance(term, AttributeTerm):
            self.read.append(f"{term.instance.name}.{term.attribute_name}")
        return super().value_of_term(term=term)


def which_facts_were_read() -> Shown:
    """
    Which facts an answer rests on, written down while it is worked out.
    """
    _, parts = make_workshop(parts=1)
    reader = ReadFacts()
    part = literal(parts[0])
    evaluate_condition(part.temperature > part.made_by.limit, state=reader)
    return Shown(
        should_be=["machine 0.limit", "part 0.made_by", "part 0.temperature"],
        came_out=sorted(reader.read),
    )


def which_facts_a_python_function_read() -> Shown:
    """
    The same when the condition is a Python function that reads the temperature.
    """
    _, parts = make_workshop(parts=1)
    reader = ReadFacts()
    evaluate_condition(is_hot(part=literal(parts[0])), state=reader)
    return Shown(should_be=["part 0.temperature"], came_out=sorted(reader.read))


def one_answer_at_a_time() -> Shown:
    """
    Taking the first answer of ten thousand parts reads only the parts up to it.
    """
    _, parts = make_workshop(parts=10_000)
    reader = ReadFacts()
    part = variable(Part, parts)
    first = next(
        iter(a(entity(part).where(part.temperature > 70)).evaluate(state=reader))
    )
    return Shown(should_be=("part 1", 2), came_out=(first.name, len(reader.read)))


# %% other facts than the real ones


def what_if_a_fact_were_different() -> Shown:
    """
    Which parts would be hot if part 0 had 95 degrees; the real part stays as it is.
    """
    _, parts = make_workshop(parts=3)
    state = State().add_facts(literal(parts[0]).temperature == 95.0)
    part = variable(Part, parts)
    query = a(entity(part).where(part.temperature > 70))
    return Shown(
        should_be=(["part 0", "part 1"], ["part 1"], 40.0),
        came_out=(
            names_of(query.tolist(state=state)),
            names_of(query.tolist()),
            parts[0].temperature,
        ),
    )


def what_if_inside_a_python_function() -> Shown:
    """
    The same, where a Python function reads the temperature.

    It reads the real one.
    """
    _, parts = make_workshop(parts=3)
    state = State().add_facts(literal(parts[0]).temperature == 95.0)
    part = variable(Part, parts)
    return Shown(
        should_be=["part 0", "part 1"],
        came_out=names_of(a(entity(part).where(is_hot(part=part))).tolist(state=state)),
    )


def what_if_inside_a_property() -> Shown:
    """
    The same with a property that compares temperature and limit.
    """
    _, parts = make_workshop(parts=3)
    state = State().add_facts(literal(parts[0]).temperature == 95.0)
    part = variable(Part, parts)
    real = names_of(one for one in parts if one.too_hot)
    return Shown(
        should_be=sorted(["part 0", *real]),
        came_out=names_of(a(entity(part).where(part.too_hot)).tolist(state=state)),
    )


# %% replacing a piece of the work


@dataclass(kw_only=True)
class RoundedTemperatures(LiveTermReader):
    """
    Gives every temperature rounded to tens: one step of the evaluation, replaced.
    """

    def value_of_term(self, *, term: GroundTerm) -> TermValue | None:
        """
        Rounds temperatures and leaves :meth:`LiveTermReader.value_of_term` the rest.
        """
        read = super().value_of_term(term=term)
        if isinstance(term, AttributeTerm) and term.attribute_name == "temperature":
            return TermValue(value=round(read.value, -1))
        return read


def replace_how_a_value_is_read() -> Shown:
    """
    Which parts are above 75 when temperatures are rounded to tens first.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = a(entity(part).where(part.temperature > 75))
    return Shown(
        should_be=names_of(one for one in parts if round(one.temperature, -1) > 75),
        came_out=names_of(query.tolist(state=RoundedTemperatures())),
    )


def two_evaluations_of_one_query_at_once() -> Shown:
    """
    One query object read in two places at the same time.
    """
    _, parts = make_workshop(parts=30)
    part = variable(Part, parts)
    query = a(entity(part).where(and_(part.temperature > 60, part.weight > 2)))
    alone = [one.name for one in query.evaluate()]
    pairs = list(zip(query.evaluate(), query.evaluate()))
    return Shown(
        should_be=[(name, name) for name in alone],
        came_out=[(first.name, second.name) for first, second in pairs],
    )
