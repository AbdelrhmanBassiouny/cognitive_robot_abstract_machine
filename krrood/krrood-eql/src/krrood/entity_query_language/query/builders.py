"""
Query builders for the Entity Query Language.

This module defines builder classes that collect metadata and produce symbolic
expressions for filtering,  grouping, ordering, and quantifying query results.
"""

from __future__ import annotations

import uuid
from abc import ABC
from dataclasses import dataclass, field
from functools import cached_property

from ordered_set import OrderedSet
from typing_extensions import Callable, TYPE_CHECKING

from krrood.entity_query_language.core.base_expressions import (
    SymbolicExpression,
    Selectable,
)
from krrood.entity_query_language.operators.core_logical_operators import (
    chained_logic,
    AND,
)
from krrood.entity_query_language.exceptions import (
    NoConditionsProvided,
    LiteralConditionError,
    AggregatorInWhereConditionsError,
    NonAggregatorInHavingConditionsError,
    NonAggregatedSelectedVariablesError,
)
from krrood.entity_query_language.query.quantifiers import (
    ResultQuantificationConstraint,
    ResultQuantifier,
    An,
)
from krrood.entity_query_language.query.grouped_operands import GroupedOperands
from krrood.entity_query_language.query.operations import (
    Where,
    Having,
    GroupedBy,
)
from krrood.entity_query_language.operators.aggregators import Aggregator, CountAll
from krrood.entity_query_language.core.variable import (
    Literal,
)
from krrood.entity_query_language.core.mapped_variable import MappedVariable
from krrood.patterns.caching import memoize
import builtins

if TYPE_CHECKING:
    from krrood.entity_query_language.factories import ConditionType
    from krrood.entity_query_language.query.query import Query


@dataclass(kw_only=True)
class ExpressionBuilder(ABC):
    """
    Base class for builder classes of symbolic expressions.

    This class collects meta-data about expressions to finally build the expression.
    """

    query: Query
    """
    The query that the expression is being built for.
    """
    _built_expression: SymbolicExpression | None = field(init=False, default=None)
    """
    The expression that is built from the metadata.
    """

    @property
    def expression(self) -> SymbolicExpression:
        """
        :return: The expression that is built from the metadata.
        """
        if self._built_expression is not None:
            return self._built_expression
        self._built_expression = self.build()
        return self._built_expression

    def build(self) -> SymbolicExpression:
        """
        :return: The expression that is built from the metadata.
        """

    def __hash__(self) -> int:
        return hash((self.__class__, self.query))


@dataclass(kw_only=True, eq=False)
class FilterBuilder(ExpressionBuilder, ABC):
    """
    Metadata for Filter subclasses.
    """

    conditions: tuple[ConditionType, ...]
    """
    The conditions that must be satisfied.
    """

    def __post_init__(self):
        self.assert_correct_conditions()

    def assert_correct_conditions(self):
        """
        :raises NoConditionsProvided: If no conditions are provided.
        :raises LiteralConditionError: If any of the conditions is a literal expression.
        """
        # If there are no conditions raise error.
        if len(self.conditions) == 0:
            raise NoConditionsProvided(query=self.query)

        # If there's a constant condition raise error.
        literal_expressions = [
            exp for exp in self.conditions if not isinstance(exp, SymbolicExpression)
        ]
        if literal_expressions:
            raise LiteralConditionError(
                query=self.query, literal_conditions=literal_expressions
            )

    @cached_property
    def conditions_expression(self) -> SymbolicExpression:
        """
        :return: The expression representing the conditions of the Filter.
        """
        return chained_logic(AND, *self.conditions)


@dataclass(kw_only=True, eq=False)
class WhereBuilder(FilterBuilder):
    """
    Metadata for the `Where` Filter.
    """

    def assert_correct_conditions(self):
        """
        Assert that the where conditions are correct.

        :raises AggregatorInWhereConditionsError: If the where conditions contain any
            aggregators.
        """
        super().assert_correct_conditions()
        operands = GroupedOperands()
        for condition in self.conditions:
            operands.add_aggregated(expression=condition)
        if operands.aggregators:
            raise AggregatorInWhereConditionsError(
                aggregators=tuple(operands.aggregators), query=self.query
            )

    def build(self) -> Where:
        return Where(_child_=self.conditions_expression)


@dataclass(kw_only=True, eq=False)
class HavingBuilder(FilterBuilder):
    """
    Metadata for the `Having` Filter.
    """

    grouped_by: GroupedBy = field(kw_only=True, default=None)
    """
    The GroupedBy expression associated with the having Filter, as the having conditions
    are applied on the aggregations of grouped results.
    """

    def build(self) -> Having:
        """
        See :meth:`ExpressionBuilder.build`.

        :raises NonAggregatorInHavingConditionsError: If a condition reads something that
            differs between the rows of a group.
        """
        grouped_by_builder = self.query._grouped_by_builder_
        operands = GroupedOperands(
            variables_to_group_by=(
                grouped_by_builder.variables_to_group_by if grouped_by_builder else ()
            )
        )
        for condition in self.conditions:
            operands.add_aggregated(expression=condition)
        if operands.ungrouped_beside_aggregators:
            raise NonAggregatorInHavingConditionsError(
                non_aggregators=tuple(operands.ungrouped_beside_aggregators),
                query=self.query,
            )
        return Having(left=self.grouped_by, right=self.conditions_expression)


@dataclass(kw_only=True, eq=False)
class GroupedByBuilder(ExpressionBuilder):
    """
    Metadata for the GroupedBy operation.
    """

    variables_to_group_by: tuple[Selectable, ...] = ()
    """
    The variables to group the results by their values.
    """

    def __post_init__(self):
        self.assert_correct_selected_variables()

    def build(self) -> GroupedBy:
        """
        See :meth:`ExpressionBuilder.build`.

        :raises NonAggregatedSelectedVariablesError: If an expression with an aggregator
            in the selection or the ordering has no single value for a group.
        """
        operands = self.grouped_operands
        where = self.query._where_expression_
        children = OrderedSet()
        if where:
            children.add(where)
        children.update(operands.non_aggregators)
        children.update(self.variables_to_group_by)
        return GroupedBy(
            _operation_children_=tuple(children),
            aggregators=tuple(operands.aggregators),
            variables_to_group_by=tuple(self.variables_to_group_by),
            computed_from_group_keys=tuple(operands.computed_from_group_keys),
        )

    @memoize
    def assert_correct_selected_variables(self):
        """
        Assert that the selected variables are correct.

        :raises UsageError: If the selected variables are not valid.
        """
        operands = self.operands_in_selection
        self.assert_one_value_for_each_group(operands=operands)
        if operands.aggregators and not all(
            self.variable_is_in_or_derived_from_a_grouped_by_variable(variable=v)
            for v in operands.non_aggregators
        ):
            raise NonAggregatedSelectedVariablesError(
                grouped_by_builder=self,
                non_aggregated_variables=list(operands.non_aggregators),
                aggregated_variables=list(operands.aggregators),
                query=self.query,
            )

    def assert_one_value_for_each_group(self, *, operands: GroupedOperands) -> None:
        """
        :param operands: The operands of the expressions to check.
        :raises NonAggregatedSelectedVariablesError: If an expression around an
            aggregator also reads something that differs between the rows of a group.
        """
        if operands.ungrouped_beside_aggregators:
            raise NonAggregatedSelectedVariablesError(
                grouped_by_builder=self,
                non_aggregated_variables=list(operands.ungrouped_beside_aggregators),
                aggregated_variables=list(operands.aggregators),
                query=self.query,
            )

    @memoize
    def variable_is_in_or_derived_from_a_grouped_by_variable(
        self, *, variable: SymbolicExpression
    ) -> bool:
        """
        Check if the variable is in or derived from a grouped by variable.

        :param variable: The variable to check.
        """
        if variable._id_ in self.ids_of_variables_to_group_by:
            return True
        elif variable._id_ in self.ids_of_aggregated_variables:
            return False
        elif isinstance(variable, MappedVariable) and any(
            self.variable_is_in_or_derived_from_a_grouped_by_variable(variable=d)
            for d in variable._descendants_
        ):
            return True
        else:
            return False

    @cached_property
    def ids_of_aggregated_variables(self) -> tuple[uuid.UUID, ...]:
        """
        :return: A tuple of ids of aggregated variables.
        """
        return tuple(
            v._child_._id_
            for v in self.aggregators_in_selected_variables
            if v._child_ is not None
        )

    @cached_property
    def ids_of_variables_to_group_by(self) -> tuple[uuid.UUID, ...]:
        """
        :return: A tuple of the binding IDs of the variables to group by.
        """
        return tuple(var._id_ for var in self.variables_to_group_by)

    @property
    def operands_in_selection(self) -> GroupedOperands:
        """
        :return: The operands of the selected variables.
        """
        operands = GroupedOperands(variables_to_group_by=self.variables_to_group_by)
        for variable in self.query._selected_variables_:
            operands.add_selected(expression=variable)
        return operands

    @cached_property
    def grouped_operands(self) -> GroupedOperands:
        """
        :return: The aggregators used in the query, and what the query reads outside
            them or aggregates.
        """
        operands = self.operands_in_selection
        if self.query._ordered_by_builder_:
            operands.add_ordered_by(expression=self.query._ordered_by_builder_.variable)
        self.assert_one_value_for_each_group(operands=operands)
        if self.query._having_builder_:
            for condition in self.query._having_builder_.conditions:
                operands.add_aggregated(expression=condition)
        operands.non_aggregators.update(
            aggregator._child_
            for aggregator in operands.aggregators
            if not isinstance(aggregator, CountAll)
        )
        return operands

    @cached_property
    def aggregators_and_non_aggregators_in_ordered_by(
        self,
    ) -> tuple[list[Aggregator], list[Selectable]]:
        if not self.query._ordered_by_builder_:
            return [], []

        variable = self.query._ordered_by_builder_.variable

        if isinstance(variable, Aggregator):
            return [variable], (
                [variable._child_] if variable._child_ is not None else []
            )

        return [], [variable]

    @cached_property
    def aggregators_in_selected_variables(self) -> tuple[Aggregator, ...]:
        """
        :return: A tuple of aggregators in the selected variables of the query.
        """
        return tuple(
            var
            for var in self.query._selected_variables_
            if isinstance(var, Aggregator)
        )


@dataclass(kw_only=True, eq=False)
class QuantifierBuilder(ExpressionBuilder):
    """
    Holds the result-quantifier specification (kind ``An``/``The`` and an optional constraint) that
    the query's quantification pipeline stage enforces.
    """

    type: builtins.type[ResultQuantifier] = An
    """
    The kind of quantifier requested.
    """

    quantification_constraint: ResultQuantificationConstraint | None = None
    """
    The quantification constraint that must be satisfied, if any.
    """


@dataclass(kw_only=True, eq=False)
class OrderedByBuilder(ExpressionBuilder):
    """
    Holds the ordering specification (variable, direction, key) that the query's ordering pipeline
    stage applies.
    """

    variable: Selectable
    """
    The variable to order by.
    """

    descending: bool = False
    """
    Whether to order the results in descending order.
    """

    key: Callable | None = None
    """
    A function to extract the key from the variable value.
    """
