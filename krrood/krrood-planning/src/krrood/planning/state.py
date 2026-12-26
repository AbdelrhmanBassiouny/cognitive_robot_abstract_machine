"""
States that assign values to ground terms, and add and remove objects, without changing
live objects, and the changes that make one state from another.
"""

from __future__ import annotations

import collections.abc
import copy
from dataclasses import dataclass, field
from functools import cached_property, reduce

from typing_extensions import TYPE_CHECKING, Any, Iterable, Iterator

from krrood.class_diagrams.collection_kind import CollectionKind
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.factories import (
    ConditionType,
    an,
    and_,
    changed_state,
    concatenation,
    entity,
    inference,
)
from krrood.entity_query_language.ground_term import (
    CallResults,
    FunctionKey,
    GroundTerm,
    LiveTermReader,
    TermReader,
    TermReaderChange,
    TermValue,
)
from krrood.entity_query_language.evaluation_context import EvaluationContext
from krrood.entity_query_language.operators.aggregators import Aggregator
from krrood.entity_query_language.predicate import Predicate, RenderedFields
from krrood.entity_query_language.verbalization.vocabulary.parts_of_speech import (
    Noun,
    Verb,
    clause,
)
from krrood.entity_query_language.query.query import Entity
from krrood.entity_query_language.utils import T
from krrood.planning.exceptions import (
    AssignedValueHasWrongType,
    ConflictingAssignments,
    InsertedElementHasWrongType,
    TermReaderIsNotAState,
    ValueIsNotACollection,
)
from krrood.planning.fact import Fact

if TYPE_CHECKING:
    from krrood.entity_query_language.verbalization.fragments.base import (
        VerbalizationFragment,
    )
    from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
    from krrood.planning.effect import Effect

# %% objects that exist


@dataclass(kw_only=True, eq=False)
class ObjectExists(Predicate):
    """
    Whether an object exists in the state the query is evaluated in.
    """

    checked_object: Any
    """
    The object, which a literal names even where it does not exist.
    """

    def __call__(self) -> bool:
        term_reader = EvaluationContext.current_term_reader()
        return any(term_reader.existing_values(values=(self.checked_object,)))

    @classmethod
    def _verbalization_fragment_(
        cls, *, fields: RenderedFields
    ) -> VerbalizationFragment:
        return clause(Noun(content=fields["checked_object"]), Verb(lemma="exist"))


# %% changes


@dataclass(kw_only=True, frozen=True)
class CollectionInsertion:
    """
    Elements inserted into a collection, after the elements it holds where it is
    ordered.
    """

    elements: tuple[Any, ...]
    """
    The inserted elements, in the order they were inserted.
    """

    def insert_into(self, *, collection: Any) -> Any:
        """
        :param collection: A collection of elements, which is left unchanged.
        :return: A copy of *collection*, of the same type, that also holds
            :attr:`elements`.
        """
        inserted = copy.copy(collection)
        if isinstance(inserted, collections.abc.MutableSequence):
            inserted.extend(self.elements)
            return inserted
        if isinstance(inserted, collections.abc.MutableSet):
            inserted.update(self.elements)
            return inserted
        return type(collection)((*collection, *self.elements))

    def extend(self, *, later_insertion: CollectionInsertion) -> CollectionInsertion:
        """
        :param later_insertion: Elements inserted after these.
        :return: The insertion of these elements and then those of *later_insertion*;
            this insertion is left unchanged.
        """
        return CollectionInsertion(elements=(*self.elements, *later_insertion.elements))


@dataclass(kw_only=True, frozen=True)
class StateChange(TermReaderChange):
    """
    What one binding of an effect, or every change of an application merged, changes in
    the state it is made to.
    """

    assignments: dict[GroundTerm, Any] = field(default_factory=dict)
    """
    The new value of every ground term the change assigns.
    """

    insertions: dict[GroundTerm, CollectionInsertion] = field(default_factory=dict)
    """
    The elements the change inserts into the collection each ground term holds.
    """

    added_objects: tuple[Any, ...] = ()
    """
    The objects the change adds.
    """

    removed_objects: tuple[Any, ...] = ()
    """
    The objects the change removes.
    """

    @classmethod
    def from_assignment(cls, *, term: GroundTerm, value: Any) -> StateChange:
        """
        :param term: The ground term to assign.
        :param value: Its new value.
        :return: The change that assigns *value* to *term*.
        :raises MissingGroundTerm: If *term* does not exist.
        :raises AssignmentBypassesSetter: If live objects set *term* through code of
            their own class.
        :raises AssignedValueHasWrongType: If *value* is not of the type the class
            diagram declares for *term*.
        """
        Fact.check_term_can_change(term=term)
        if not term.accepts_value(value=value):
            raise AssignedValueHasWrongType(term=term, value=value)
        return cls(assignments={term: value})

    @classmethod
    def from_insertion(
        cls, *, term: GroundTerm, collection: Any, element: Any
    ) -> StateChange:
        """
        :param term: The ground term whose collection takes the element.
        :param collection: The value of *term*.
        :param element: The inserted element.
        :return: The change that inserts *element* into the collection of *term*.
        :raises ValueIsNotACollection: If *collection* is not a collection of elements.
        :raises InsertedElementHasWrongType: If the class diagram does not declare
            *element* an element of *term*'s collection.
        """
        if not isinstance(collection, CollectionKind.ELEMENT_SEQUENCE.value):
            raise ValueIsNotACollection(term=term, value=collection)
        Fact.check_term_can_change(term=term)
        if not term.accepts_element(element=element):
            raise InsertedElementHasWrongType(term=term, element=element)
        return cls(insertions={term: CollectionInsertion(elements=(element,))})

    @classmethod
    def query_of_changes(
        cls,
        *,
        change: SymbolicExpression,
        selected_expressions: tuple[SymbolicExpression, ...],
        condition: ConditionType | None,
        grouping_expressions: tuple[SymbolicExpression, ...] = (),
    ) -> Entity[StateChange]:
        """
        :param change: The expression whose value, for one binding, is its change.
        :param selected_expressions: The expressions whose values tell bindings apart.
        :param condition: The condition a binding satisfies to make a change, or
            ``None`` for every binding.
        :param grouping_expressions: The expressions the change aggregates over the
            values of, or none where it aggregates nothing.
        :return: The query whose results, evaluated in a state, are the change of each
            distinct binding, or of each group, where *condition* holds.
        """
        query = an(change)
        if condition is not None:
            query = query.where(condition)
        if grouping_expressions:
            return query.grouped_by(*grouping_expressions)
        return query.distinct(*selected_expressions)

    @classmethod
    def query_of_assignments(
        cls, *, fact: Fact, condition: ConditionType | None = None
    ) -> Entity[StateChange]:
        """
        :param fact: The fact whose ground terms are assigned its value.
        :param condition: The condition a binding satisfies to be assigned, or ``None``
            for every binding.
        :return: The query whose results, evaluated in a state, are the assignment of
            each ground term *fact* reads there; an aggregate value is aggregated over
            the bindings of each ground term.
        """
        value_aggregates = isinstance(fact.value, Aggregator)
        return cls.query_of_changes(
            change=inference(cls.from_assignment)(
                term=fact.bound_ground_term(expression=fact.expression),
                value=fact.value,
            ),
            selected_expressions=fact.selected_expressions,
            condition=condition,
            grouping_expressions=(
                fact.expression._ground_term_operands_ if value_aggregates else ()
            ),
        )

    def merge_change(self, *, simultaneous_change: StateChange) -> StateChange:
        """
        :raises ConflictingAssignments: If the two changes give a ground term different
            values.
        """
        for term, value in simultaneous_change.assignments.items():
            if term in self.assignments and self.assignments[term] != value:
                raise ConflictingAssignments(
                    term=term, first_value=self.assignments[term], second_value=value
                )
        insertions = dict(self.insertions)
        for term, insertion in simultaneous_change.insertions.items():
            earlier = insertions.get(term)
            insertions[term] = (
                insertion
                if earlier is None
                else earlier.extend(later_insertion=insertion)
            )
        return StateChange(
            assignments=self.assignments | simultaneous_change.assignments,
            insertions=insertions,
            added_objects=(*self.added_objects, *simultaneous_change.added_objects),
            removed_objects=(
                *self.removed_objects,
                *simultaneous_change.removed_objects,
            ),
        )

    def apply_to(self, *, term_reader: TermReader) -> State:
        """
        :raises TermReaderIsNotAState: If *term_reader* is neither a :class:`State` nor
            the live objects.
        """
        if isinstance(term_reader, State):
            return term_reader._apply_change_(change=self)
        if isinstance(term_reader, CallResults):
            return self.apply_to(term_reader=term_reader.term_reader)
        if isinstance(term_reader, LiveTermReader):
            return State()._apply_change_(change=self)
        raise TermReaderIsNotAState(term_reader=term_reader)


# %% states


@dataclass(kw_only=True, frozen=True)
class State(TermReader):
    """
    A valuation of *fluents*: ground terms whose value a state can change, each with its
    :class:`~krrood.entity_query_language.ground_term.FunctionKey` as fluent symbol. A
    derived fluent, such as a predicate, follows the state only where its body is EQL;
    once assigned, it keeps the assigned value and no longer follows its inputs.

    >>> from dataclasses import dataclass
    >>> from krrood.entity_query_language.factories import a, literal
    >>> @dataclass
    ... class Box:
    ...     color: str
    >>> box = Box("red")
    >>> state = State().add_facts(literal(box).color == "blue")
    >>> a(Box).from_(domain=[box]).color.tolist(state=state)
    ['blue']
    >>> box.color
    'red'
    """

    assignments: dict[GroundTerm, Any] = field(default_factory=dict)
    """
    The value of every ground term this state changes.

    Never mutated; a changed state is a new :class:`State`.
    """

    added_objects: dict[int, Any] = field(default_factory=dict)
    """
    The objects this state adds to the live symbol graph's instances, keyed by their
    :func:`id`. A variable without a domain ranges over them too.

    Never mutated; a changed state is a new :class:`State`.
    """

    insertions: dict[GroundTerm, CollectionInsertion] = field(default_factory=dict)
    """
    The elements this state inserts into the collection each ground term holds, on top
    of its assigned or live value.

    Never mutated; a changed state is a new :class:`State`.
    """

    removed_objects: dict[int, Any] = field(default_factory=dict)
    """
    The objects this state removes from the live symbol graph's instances, keyed by
    their :func:`id`. Every variable domain, and every ground term whose value is a
    collection of elements, reads without them; a literal still names its object.

    Never mutated; a changed state is a new :class:`State`.
    """

    def __hash__(self) -> int:
        """
        :return: A hash of what this state changes, so equal states hash alike.
        """
        return hash(
            (
                frozenset(self.assignments),
                frozenset(self.insertions),
                frozenset(self.added_objects),
                frozenset(self.removed_objects),
            )
        )

    @cached_property
    def assigned_functions(self) -> frozenset[FunctionKey]:
        """
        :return: The :attr:`~krrood.entity_query_language.ground_term.GroundTerm.function_key`
            of every ground term this state assigns or inserts into.
        """
        return frozenset(
            term.function_key for term in (*self.assignments, *self.insertions)
        )

    def add_facts(self, *facts: SymbolicExpression) -> State:
        """
        :param facts: Conditions that each fix the value of ground terms, as
            :meth:`~krrood.planning.fact.Fact.from_condition` reads them. A fact whose
            expression has variables fixes the ground term for every binding of them.
        :return: A new state that assigns the values *facts* state on top of this
            state's own assignments, a later value winning where two assign a ground term.
            Each fact reads its bindings and values in the state the facts before it
            build.
        """
        return reduce(
            lambda state, fact: State._query_of_changed_state_(
                changes=(
                    StateChange.query_of_assignments(
                        fact=Fact.from_condition(condition=fact)
                    ),
                )
            ).first(state=state),
            facts,
            self,
        )

    @classmethod
    def apply_effects(cls, *effects: Effect) -> Entity[State]:
        """
        :param effects: The effects to apply.
        :return: The query whose one result, evaluated in a state, is the state the
            changes of every effect, read in that state and made at once, make of it.
        :raises ConflictingAssignments: When evaluated, if two changes give a ground term
            different values.
        """
        return cls._query_of_changed_state_(
            changes=tuple(effect.get_change_to_state_query() for effect in effects)
        )

    @classmethod
    def apply_action(cls, *, action: AssertiveKnowledgeAction) -> Entity[State]:
        """
        :param action: A ground action.
        :return: The query whose result, evaluated in a state, is the state
            :meth:`apply_effects` makes of it with the effects of *action*; it has no
            result where the precondition of *action* fails or an object a parameter of
            *action* holds does not exist.
        """
        symbolic_action = action.to_symbolic()
        parameters_exist = (
            ObjectExists(checked_object=parameter)
            for parameter in symbolic_action.parameter_values.values()
        )
        return an(entity(cls.apply_effects(*symbolic_action.effects()))).where(
            and_(*parameters_exist, symbolic_action.precondition())
        )

    @classmethod
    def _query_of_changed_state_(
        cls, *, changes: tuple[Entity[StateChange], ...]
    ) -> Entity[State]:
        """
        :param changes: The queries of the changes to make at once.
        :return: The query whose one result, evaluated in a state, is the state the
            results of *changes* make of it.
        """
        return an(
            entity(changed_state(concatenation(*changes), empty_change=StateChange()))
        )

    def _apply_change_(self, *, change: StateChange) -> State:
        """
        :param change: What an effect changes.
        :return: A new state that makes *change* on top of this state; an assignment
            drops what this state inserted into its ground term.
        """
        insertions = {
            term: insertion
            for term, insertion in self.insertions.items()
            if term not in change.assignments
        }
        for term, insertion in change.insertions.items():
            earlier = insertions.get(term)
            insertions[term] = (
                insertion
                if earlier is None
                else earlier.extend(later_insertion=insertion)
            )
        return (
            State(
                assignments=self.assignments | change.assignments,
                insertions=insertions,
                added_objects=self.added_objects,
                removed_objects=self.removed_objects,
            )
            .add_objects(*change.added_objects)
            .remove_objects(*change.removed_objects)
        )

    def add_objects(self, *objects: Any) -> State:
        """
        :param objects: The objects to add.
        :return: A new state in which *objects* exist, whether this state removed them
            or never had them.
        """
        added_ids = {id(added) for added in objects}
        return State(
            assignments=self.assignments,
            insertions=self.insertions,
            added_objects=self.added_objects | {id(added): added for added in objects},
            removed_objects={
                identifier: removed
                for identifier, removed in self.removed_objects.items()
                if identifier not in added_ids
            },
        )

    def remove_objects(self, *objects: Any) -> State:
        """
        :param objects: The objects to remove.
        :return: A new state in which *objects* do not exist, whether they are live or
            this state added them.
        """
        removed_ids = {id(removed) for removed in objects}
        return State(
            assignments=self.assignments,
            insertions=self.insertions,
            added_objects={
                identifier: added
                for identifier, added in self.added_objects.items()
                if identifier not in removed_ids
            },
            removed_objects=self.removed_objects
            | {id(removed): removed for removed in objects},
        )

    def value_of_term(self, *, term: GroundTerm) -> TermValue | None:
        if term.function_key not in self.assigned_functions:
            return self._without_removed_objects_(term_value=term.live_term_value())
        if term in self.assignments:
            term_value = TermValue(value=self.assignments[term])
        else:
            term_value = term.live_term_value()
        insertion = self.insertions.get(term)
        if term_value is not None and insertion is not None:
            term_value = TermValue(
                value=insertion.insert_into(collection=term_value.value)
            )
        return self._without_removed_objects_(term_value=term_value)

    def _without_removed_objects_(
        self, *, term_value: TermValue | None
    ) -> TermValue | None:
        """
        :param term_value: The value of a ground term, or ``None`` where it has none.
        :return: *term_value* as :meth:`without_removed_objects` reads its value.
        """
        if term_value is None:
            return None
        return TermValue(value=self.without_removed_objects(value=term_value.value))

    def without_removed_objects(self, *, value: Any) -> Any:
        """
        :param value: The value of a ground term.
        :return: *value* without the objects this state removes when it is a collection
            of elements that holds any of them, as a new collection of the same type;
            otherwise *value* itself.
        """
        if not isinstance(value, CollectionKind.ELEMENT_SEQUENCE.value):
            return value
        if not any(id(element) in self.removed_objects for element in value):
            return value
        return type(value)(
            element for element in value if id(element) not in self.removed_objects
        )

    def existing_values(self, *, values: Iterable[T]) -> Iterator[T]:
        return (value for value in values if id(value) not in self.removed_objects)

    def added_instances_of(self, *, type_: type[T]) -> Iterator[T]:
        return (
            added for added in self.added_objects.values() if isinstance(added, type_)
        )
