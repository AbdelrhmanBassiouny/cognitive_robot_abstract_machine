"""
The parts of a query's expressions that a grouping computes the values of.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

from ordered_set import OrderedSet
from typing_extensions import Iterator

from krrood.entity_query_language.core.base_expressions import (
    Selectable,
    SymbolicExpression,
)
from krrood.entity_query_language.core.variable import (
    ExternallySetVariable,
    InstantiatedVariable,
    Literal,
)
from krrood.entity_query_language.enums import DomainSource
from krrood.entity_query_language.operators.aggregators import Aggregator
from krrood.entity_query_language.query.query_modifiers import HasQueryModifiers


@dataclass(kw_only=True)
class GroupedOperands:
    """
    The aggregators in some expressions, and what those expressions read outside them.

    An expression around an aggregator, such as ``count(robot) + 1``, has one value for
    a whole group, so it stands for its operands. Any other expression has a value for
    every row of the group, and stands for itself.
    """

    aggregators: OrderedSet[Aggregator]
    """
    The aggregators, each once.
    """

    non_aggregators: OrderedSet[SymbolicExpression]
    """
    The largest expressions without an aggregator in them.
    """

    @classmethod
    def from_expressions(cls, *expressions: SymbolicExpression) -> GroupedOperands:
        """
        :param expressions: The expressions to read.
        :return: The operands of all of them.
        """
        operands = cls(aggregators=OrderedSet(), non_aggregators=OrderedSet())
        for expression in expressions:
            operands._add_operands_of_expression(expression=expression)
        return operands

    @classmethod
    def from_conditions(cls, *conditions: SymbolicExpression) -> GroupedOperands:
        """
        :param conditions: The conditions to read, which stand for what they compare.
        :return: The operands of all of them.
        """
        return cls.from_expressions(
            *itertools.chain.from_iterable(
                cls._expressions_compared_by(condition=condition)
                for condition in conditions
            )
        )

    @classmethod
    def _expressions_compared_by(
        cls, *, condition: SymbolicExpression
    ) -> Iterator[SymbolicExpression]:
        """
        :param condition: A condition, or an expression one compares.
        :return: The outermost expressions in it that have a value of their own, without
            constants and subqueries.
        """
        if isinstance(condition, (Literal, HasQueryModifiers)):
            return
        if isinstance(condition, Selectable):
            yield condition
            return
        for child in condition._children_:
            yield from cls._expressions_compared_by(condition=child)

    def update(self, *, other: GroupedOperands) -> None:
        """
        :param other: The operands to add to these.
        """
        self.aggregators.update(other.aggregators)
        self.non_aggregators.update(other.non_aggregators)

    def _add_operands_of_expression(self, *, expression: SymbolicExpression) -> None:
        """
        :param expression: The expression whose operands to add.
        """
        if isinstance(expression, Aggregator):
            self.aggregators.add(expression)
            return
        if (
            isinstance(expression, ExternallySetVariable)
            and expression._domain_source_ == DomainSource.DEDUCTION
        ):
            return
        if isinstance(expression, HasQueryModifiers):
            self.non_aggregators.add(expression)
            return
        # A constant or a subquery has the same value for every row of a group.
        nested = GroupedOperands.from_expressions(
            *(
                child
                for child in expression._children_
                if not isinstance(child, (Literal, HasQueryModifiers))
            )
        )
        if nested.aggregators or isinstance(expression, InstantiatedVariable):
            self.update(other=nested)
            return
        self.non_aggregators.add(expression)
