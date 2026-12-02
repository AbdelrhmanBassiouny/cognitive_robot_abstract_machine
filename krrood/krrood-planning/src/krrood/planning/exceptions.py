"""
Errors raised while building states and applying actions to them.
"""

from __future__ import annotations

from dataclasses import dataclass

from typing_extensions import Any

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.ground_term import GroundTerm, TermReader
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.exceptions import DataclassException

# %% facts


@dataclass(kw_only=True)
class ConditionIsNotAFact(DataclassException):
    """
    A condition that does not fix the value of a ground term was given as a fact.
    """

    condition: Any
    """
    The condition that was given.
    """

    def error_message(self) -> str:
        return f"{self.condition} does not fix the value of a ground term."

    def suggest_correction(self) -> str:
        return (
            "State a fact as 'expression == value' for an attribute, index or call, as a "
            "predicate for it to hold, or as not_(predicate) for it not to hold."
        )


@dataclass(kw_only=True)
class ComparisonIsNotAnEquality(ConditionIsNotAFact):
    """
    A fact compares a ground term by other than equality, which constrains its value
    without fixing it.
    """

    condition: Comparator
    """
    The comparison that was given.
    """

    def error_message(self) -> str:
        return (
            f"{self.condition} compares with '{self.condition._name_}', which does not "
            "fix the value of the ground term; only '==' does."
        )

    def suggest_correction(self) -> str:
        return (
            "Compare the ground term with '==' to give it a value. To state that the "
            "comparison holds, write it as the body of a predicate and state the "
            "predicate: that assigns the predicate itself, not the values it compares."
        )


@dataclass(kw_only=True)
class MissingGroundTerm(DataclassException):
    """
    A fact gives a value to a ground term that does not exist, such as an attribute the
    instance does not have.
    """

    term: GroundTerm
    """
    The ground term that does not exist.
    """

    def error_message(self) -> str:
        return f"{self.term} has no value, so a fact cannot assign it."

    def suggest_correction(self) -> str:
        return "Assign only attributes the instance has and keys the container stores."


@dataclass(kw_only=True)
class AssignmentBypassesSetter(DataclassException):
    """
    A fact gives a value to a ground term that live objects set through code of their
    own class, such as a property setter, which a state never runs.
    """

    term: GroundTerm
    """
    The ground term whose setting runs code.
    """

    def error_message(self) -> str:
        return (
            f"Setting {self.term} on a live object runs code of its class, which may "
            "change more than this ground term; a state would only store the value."
        )

    def suggest_correction(self) -> str:
        return (
            "Assign the plain fields the setter stores, and state what else it changes "
            "as derived ground terms (EQL rules or symbolic functions) or as further facts."
        )


@dataclass(kw_only=True)
class AssignedValueHasWrongType(DataclassException):
    """
    A fact or effect gives a ground term a value of another type than the class diagram
    declares for it.
    """

    term: GroundTerm
    """
    The ground term that was given the value.
    """

    value: Any
    """
    The value it was given.
    """

    def error_message(self) -> str:
        return (
            f"{self.term} was given {self.value!r} of type {type(self.value).__name__}, "
            "which its declared type does not admit."
        )

    def suggest_correction(self) -> str:
        return "Give the ground term a value of the type its field declares."


@dataclass(kw_only=True)
class ConflictingAssignments(DataclassException):
    """
    Changes made at once, by one effect's bindings or by different effects of one
    action, give a ground term two different values.
    """

    term: GroundTerm
    """
    The ground term given both values.
    """

    first_value: Any
    """
    The value one change gives it.
    """

    second_value: Any
    """
    The different value another change gives it.
    """

    def error_message(self) -> str:
        return (
            f"Changes made at once give {self.term} both {self.first_value!r} and "
            f"{self.second_value!r}."
        )

    def suggest_correction(self) -> str:
        return (
            "Assign each ground term one value per application. Where the value names "
            "variables the ground term does not, name them in the ground term too, "
            "aggregate the value over them, as with sum or max, or write it from the "
            "ground term's own variables alone."
        )


# %% effects


@dataclass(kw_only=True)
class InsertedElementHasWrongType(DataclassException):
    """
    An effect inserts an element of another type than the class diagram declares for the
    elements of a ground term's collection, or into a ground term the class diagram does
    not declare a collection.
    """

    term: GroundTerm
    """
    The ground term whose collection the element is inserted into.
    """

    element: Any
    """
    The inserted element.
    """

    def error_message(self) -> str:
        return (
            f"{self.term} was given the element {self.element!r} of type "
            f"{type(self.element).__name__}, which its declared type does not admit as "
            "an element."
        )

    def suggest_correction(self) -> str:
        return "Insert only elements of the type the collection's field declares."


@dataclass(kw_only=True)
class ValueIsNotACollection(DataclassException):
    """
    An effect inserts an element into a ground term whose value is not a collection of
    elements.
    """

    term: GroundTerm
    """
    The ground term the effect inserts into.
    """

    value: Any
    """
    The value of the ground term, which is not a collection.
    """

    def error_message(self) -> str:
        return (
            f"{self.term} has the value {self.value!r}, which is not a collection an "
            "element can be inserted into."
        )

    def suggest_correction(self) -> str:
        return (
            "Insert only into lists, tuples and sets; assign any other value with an "
            "assignment instead."
        )


# %% states


@dataclass(kw_only=True)
class TermReaderIsNotAState(DataclassException):
    """
    Changes were made to what an evaluation reads that is neither a state nor the live
    objects.
    """

    term_reader: TermReader
    """
    What the evaluation reads ground terms with.
    """

    def error_message(self) -> str:
        return (
            f"{type(self.term_reader).__name__} is neither a State nor the live "
            "objects, so no state can be made from it."
        )

    def suggest_correction(self) -> str:
        return "Evaluate queries of changed states with a State or without a state."
