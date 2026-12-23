"""
The parts of a query's expressions that a grouping computes the values of.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from functools import cached_property

from ordered_set import OrderedSet
from typing_extensions import Iterable

from krrood.entity_query_language.core.base_expressions import (
    Selectable,
    SymbolicExpression,
)
from krrood.entity_query_language.core.variable import (
    ExternallySetVariable,
    InstantiatedVariable,
    Variable,
)
from krrood.entity_query_language.enums import DomainSource
from krrood.entity_query_language.operators.aggregators import Aggregator
from krrood.entity_query_language.query.query_modifiers import HasQueryModifiers


@dataclass(kw_only=True)
class GroupedOperands:
    """
    The operands a grouping supplies to the expressions of a query.

    An expression with an aggregator in it, such as ``count(robot) + 1``, has one value
    for a whole group, so it stands for its operands. Any other expression has a value
    for every row of the group.
    """

    variables_to_group_by: tuple[Selectable, ...] = ()
    """
    The variables the query is grouped by, each of which has one value for a group.
    """

    aggregators: OrderedSet[Aggregator] = field(default_factory=OrderedSet)
    """
    The aggregators, outside of subqueries.
    """

    non_aggregators: OrderedSet[SymbolicExpression] = field(default_factory=OrderedSet)
    """
    The expressions that stand on their own, without an aggregator.
    """

    ungrouped_beside_aggregators: OrderedSet[SymbolicExpression] = field(
        default_factory=OrderedSet
    )
    """
    The operands beside an aggregator that differ between the rows of a group, which
    leaves the expression they are in without a value for the group.
    """

    computed_from_group_keys: OrderedSet[SymbolicExpression] = field(
        default_factory=OrderedSet
    )
    """
    The operands beside an aggregator that read nothing but group keys, with the
    expressions they are made of, each of which has one value for a group.
    """

    def add_selected(self, *, expression: SymbolicExpression) -> None:
        """
        :param expression: A selected expression, whose operands to add. An instance to
            infer or a function call stands for what it is given.
        """
        if self.has_aggregator(expressions=(expression,)):
            self.add_aggregated(expression=expression)
        elif isinstance(expression, InstantiatedVariable):
            for child in expression._operation_children_:
                self.add_selected(expression=child)
        elif not self._is_deduced(expression=expression):
            self.non_aggregators.add(expression)

    def add_ordered_by(self, *, expression: SymbolicExpression) -> None:
        """
        :param expression: The expression to order the groups by, whose operands to add.
        """
        if self.has_aggregator(expressions=(expression,)):
            self.add_aggregated(expression=expression)
        else:
            self.non_aggregators.add(expression)

    def add_aggregated(self, *, expression: SymbolicExpression) -> None:
        """
        :param expression: An expression, or a condition, that is evaluated once for each
            group, whose operands to add.
        """
        if isinstance(expression, Aggregator):
            self.aggregators.add(expression)
        elif self._is_computed_from_group_keys(expression=expression):
            self._add_computed_from_group_keys(expression=expression)
        elif self.has_aggregator(expressions=(expression,)):
            for child in expression._children_:
                self.add_aggregated(expression=child)
        elif not self._is_deduced(expression=expression):
            self.ungrouped_beside_aggregators.add(expression)

    def _add_computed_from_group_keys(self, *, expression: SymbolicExpression) -> None:
        """
        :param expression: An expression computed from group keys, to add with all the
            expressions between it and the keys.
        """
        if (
            expression._ignores_bindings_
            or expression._id_ in self._ids_of_variables_to_group_by
        ):
            return
        self.computed_from_group_keys.add(expression)
        for child in expression._children_:
            self._add_computed_from_group_keys(expression=child)

    def _is_computed_from_group_keys(self, *, expression: SymbolicExpression) -> bool:
        """
        :param expression: The expression to check.
        :return: Whether everything the expression reads is a group key or the same for
            every row.
        """
        if (
            expression._ignores_bindings_
            or expression._id_ in self._ids_of_variables_to_group_by
        ):
            return True
        if isinstance(expression, (Aggregator, HasQueryModifiers, Variable)):
            return False
        return bool(expression._children_) and all(
            self._is_computed_from_group_keys(expression=child)
            for child in expression._children_
        )

    @classmethod
    def has_aggregator(cls, *, expressions: Iterable[SymbolicExpression]) -> bool:
        """
        :param expressions: The expressions to search.
        :return: Whether any of them is or contains an aggregator, outside of subqueries.
        """
        return any(
            isinstance(expression, Aggregator)
            or (
                not isinstance(expression, HasQueryModifiers)
                and cls.has_aggregator(expressions=expression._children_)
            )
            for expression in expressions
        )

    @staticmethod
    def _is_deduced(*, expression: SymbolicExpression) -> bool:
        """
        :param expression: The expression to check.
        :return: Whether a rule sets the value of the expression.
        """
        return (
            isinstance(expression, ExternallySetVariable)
            and expression._domain_source_ == DomainSource.DEDUCTION
        )

    @cached_property
    def _ids_of_variables_to_group_by(self) -> frozenset[uuid.UUID]:
        """
        :return: The identifiers of the group keys.
        """
        return frozenset(variable._id_ for variable in self.variables_to_group_by)
