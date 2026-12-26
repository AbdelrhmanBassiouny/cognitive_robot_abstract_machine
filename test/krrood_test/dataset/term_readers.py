"""
Mimics of what an evaluation reads ground terms with, such as a planning state.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import Any, Iterable, Iterator

from krrood.entity_query_language.ground_term import (
    CallResults,
    GroundTerm,
    LiveTermReader,
    TermReader,
    TermReaderChange,
    TermValue,
)
from krrood.exceptions import DataclassException
from krrood.entity_query_language.utils import T

# %% readers


@dataclass(kw_only=True)
class AssignedValueReader(TermReader):
    """
    Reads the value assigned to a ground term, and the live value of every other.
    """

    assigned_values: dict[GroundTerm, Any] = field(default_factory=dict)
    """
    The value read for each assigned ground term.
    """

    def value_of_term(self, *, term: GroundTerm) -> TermValue | None:
        if term in self.assigned_values:
            return TermValue(value=self.assigned_values[term])
        return LiveTermReader().value_of_term(term=term)

    def existing_values(self, *, values: Iterable[T]) -> Iterator[T]:
        return iter(values)

    def added_instances_of(self, *, type_: type[T]) -> Iterator[T]:
        return iter(())


# %% changes


@dataclass(kw_only=True, eq=False)
class Gauge:
    """
    Something whose reading a change assigns.
    """

    reading: int
    """
    What the gauge shows on the live object.
    """


@dataclass(kw_only=True)
class DisagreeingAssignments(DataclassException):
    """
    Two simultaneous changes assigned one ground term different values.
    """

    term: GroundTerm
    """
    The ground term both assign.
    """

    def error_message(self) -> str:
        return f"{self.term} is assigned two different values."

    def suggest_correction(self) -> str:
        return "Assign each ground term at most one value."


@dataclass(kw_only=True, frozen=True)
class AssignmentChange(TermReaderChange):
    """
    Assigns values to ground terms, on top of what an :class:`AssignedValueReader`
    already assigns.
    """

    assigned_values: dict[GroundTerm, Any] = field(default_factory=dict)
    """
    The value this change assigns to each ground term.
    """

    def merge_change(
        self, *, simultaneous_change: AssignmentChange
    ) -> AssignmentChange:
        for term, value in simultaneous_change.assigned_values.items():
            if self.assigned_values.get(term, value) != value:
                raise DisagreeingAssignments(term=term)
        return AssignmentChange(
            assigned_values=self.assigned_values | simultaneous_change.assigned_values
        )

    def apply_to(self, *, term_reader: TermReader) -> AssignedValueReader:
        if isinstance(term_reader, CallResults):
            return self.apply_to(term_reader=term_reader.term_reader)
        earlier = (
            term_reader.assigned_values
            if isinstance(term_reader, AssignedValueReader)
            else {}
        )
        return AssignedValueReader(assigned_values=earlier | self.assigned_values)
