"""
The effects of an action.

An effect describes what applying the action changes in a state, and gives the query of
these changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from typing_extensions import Any, Collection

from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.variable import InstantiatedVariable
from krrood.entity_query_language.factories import ConditionType, inference
from krrood.entity_query_language.ground_term import GroundTerm, GroundTermExpression
from krrood.entity_query_language.query.query import Entity
from krrood.planning.fact import Fact
from krrood.planning.state import StateChange

# %% effects


@dataclass(kw_only=True)
class Effect(ABC):
    """
    A change an action makes to the state it is applied in, for every binding of the
    variables the effect names.
    """

    condition: ConditionType | None = None
    """
    The condition a binding must satisfy in the state for the effect to change anything
    for it, or ``None`` for an effect that changes every binding.
    """

    @abstractmethod
    def get_change_to_state_query(self) -> Entity[StateChange]:
        """
        :return: The query of the changes this effect makes. It has one change for each
            binding that satisfies :attr:`condition`. Evaluate it in the state the action
            is applied in.
        """


@dataclass(kw_only=True)
class Assignment(Effect):
    """
    Gives ground terms the value a fact states, read in the state the action is applied
    in.

    The value may be an aggregate such as a sum. It is then computed for each ground
    term from the bindings of that ground term.
    """

    fact: SymbolicExpression
    """
    The condition that states the fact, as
    :meth:`~krrood.planning.fact.Fact.from_condition` reads it.
    """

    def get_change_to_state_query(self) -> Entity[StateChange]:
        return StateChange.query_of_assignments(
            fact=Fact.from_condition(condition=self.fact), condition=self.condition
        )


@dataclass(kw_only=True)
class ElementInsertion(Effect):
    """
    Inserts an element into a collection.

    An ordered collection gets it as its last element. Evaluating the query of this
    effect raises what :meth:`~krrood.planning.state.StateChange.from_insertion` raises.
    """

    collection: GroundTermExpression[GroundTerm, Collection[Any]]
    """
    The expression whose ground terms hold the collections.
    """

    element: SymbolicExpression
    """
    The expression whose value is inserted.
    """

    def get_change_to_state_query(self) -> Entity[StateChange]:
        return StateChange.query_of_changes(
            change=inference(StateChange.from_insertion)(
                term=Fact.bound_ground_term(expression=self.collection),
                collection=self.collection,
                element=self.element,
            ),
            selected_expressions=(
                *self.collection._ground_term_operands_,
                self.collection,
                self.element,
            ),
            condition=self.condition,
        )


@dataclass(kw_only=True)
class ObjectsEffect(Effect, ABC):
    """
    An effect on the objects that exist.
    """

    objects: SymbolicExpression
    """
    The expression whose values are the objects.
    """

    @property
    @abstractmethod
    def change(self) -> InstantiatedVariable[StateChange]:
        """
        :return: The expression that gives the change of each object of
            :attr:`objects`.
        """

    def get_change_to_state_query(self) -> Entity[StateChange]:
        return StateChange.query_of_changes(
            change=self.change,
            selected_expressions=(self.objects,),
            condition=self.condition,
        )


@dataclass(kw_only=True)
class ObjectCreation(ObjectsEffect):
    """
    Adds the objects an expression builds, such as one made with
    :func:`~krrood.entity_query_language.factories.inference`.

    .. note:: Build planned objects with ``_persist_instance_=False``, so a class whose
        instances the live symbol graph caches leaves them out of it.
    """

    @property
    def change(self) -> InstantiatedVariable[StateChange]:
        return inference(StateChange)(added_objects=(self.objects,))


@dataclass(kw_only=True)
class ObjectRemoval(ObjectsEffect):
    """
    Removes objects, which then leave every domain and collection the state reads.
    """

    @property
    def change(self) -> InstantiatedVariable[StateChange]:
        return inference(StateChange)(removed_objects=(self.objects,))
