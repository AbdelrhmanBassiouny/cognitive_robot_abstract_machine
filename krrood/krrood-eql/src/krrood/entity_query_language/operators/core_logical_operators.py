"""
This module defines the core logical operators for the Entity Query Language.

It contains implementations of basic logical operations like AND, OR, and NOT.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from typing_extensions import Iterable, Optional, TYPE_CHECKING

from krrood.entity_query_language.core.base_expressions import (
    TruthValuedExpression,
    TruthValueOperator,
    UnaryExpression,
    OperationResult,
    BinaryExpression,
    SymbolicExpression,
    Filter,
)
from krrood.entity_query_language.core.variable import Literal
from krrood.entity_query_language.utils import (
    cartesian_product_while_passing_the_bindings_around,
)

if TYPE_CHECKING:
    from krrood.entity_query_language.factories import ConditionType
    from krrood.entity_query_language.query.unstated_field_generation import (
        UnstatedFieldGeneration,
    )


@dataclass(kw_only=True, eq=False, repr=False)
class LogicalOperator(TruthValuedExpression, TruthValueOperator, ABC):
    """
    A symbolic operation that can be used to combine multiple symbolic expressions using
    logical constraints on their truth values.

    Examples are conjunction (AND), disjunction (OR), negation (NOT), and conditional
    quantification (ForALL, Exists).
    """

    @property
    def _name_(self):
        return self.__class__.__name__

    @property
    def _inputs_(self) -> tuple[SymbolicExpression, ...]:
        """
        Overrides :meth:`SymbolicExpression._inputs_`: a logical operator has a truth
        value whatever its operands lack.
        """
        return ()


@dataclass(kw_only=True, eq=False, repr=False)
class Not(LogicalOperator, UnaryExpression):
    """
    The logical negation of a symbolic expression.

    Its truth value is the opposite of its child's truth value. This is used when you
    want bindings that satisfy the negated condition (i.e., that doesn't satisfy the
    original condition).
    """

    @property
    def _inputs_(self) -> tuple[SymbolicExpression, ...]:
        """
        Overrides :meth:`LogicalOperator._inputs_`: the negation of a condition that has
        no truth value has none either.
        """
        return self._child_._inputs_

    def _evaluate__(
        self,
        *,
        sources: OperationResult,
    ) -> Iterable[OperationResult]:

        for child_result in self._evaluate_child_as_condition_(
            child=self._child_, sources=sources
        ):
            # Include child_result as previous so the satisfaction-tracking chain extends
            # through the negated child's evaluation, keeping ancestor conditions
            # reachable in the result chain.
            yield self._build_operation_result_with_truth_(
                truth=child_result.is_false,
                bindings=child_result.bindings,
                child_result=child_result,
            )


@dataclass(kw_only=True, eq=False, repr=False)
class LogicalBinaryOperator(LogicalOperator, BinaryExpression, ABC):
    """
    Abstract base class for logical operators that take two operands (i.e. have two
    children) only.
    """

    def _evaluate_operand_(
        self,
        *,
        operand: SymbolicExpression,
        sources: OperationResult,
        truth_without_value: bool = False,
    ) -> Iterable[OperationResult]:
        """
        Evaluate an operand once per binding of its inputs.

        :param operand: The operand.
        :param sources: The current OperationResult to use during evaluation.
        :param truth_without_value: The truth of the operand for a binding it has no
            value for, as when it reads an attribute of ``None``.
        :return: At least one result per binding.
        """
        unbound_inputs = [
            expression
            for expression in operand._inputs_
            if expression._id_ not in sources.bindings
        ]
        for inputs_result in cartesian_product_while_passing_the_bindings_around(
            unbound_inputs, sources
        ):
            has_value = False
            for result in self._evaluate_child_as_condition_(
                child=operand, sources=inputs_result
            ):
                has_value = True
                yield result
            if not has_value:
                yield self._build_operation_result_with_truth_(
                    truth=truth_without_value,
                    bindings=inputs_result.bindings,
                    child_result=inputs_result,
                )

    def evaluate_right(self, *, sources: OperationResult) -> Iterable[OperationResult]:
        """
        Evaluate the right operand.

        :param sources: The current OperationResult to use during evaluation.
        :return: The new bindings after evaluating the right operand.
        """
        for right_value in self._evaluate_operand_(operand=self.right, sources=sources):
            yield self._build_operation_result_with_truth_(
                truth=right_value.is_true,
                bindings=right_value.bindings,
                child_result=right_value,
            )


@dataclass(kw_only=True, eq=False, repr=False)
class AND(LogicalBinaryOperator):
    """
    A symbolic AND operation that can be used to combine multiple symbolic expressions.
    """

    @property
    def _is_filter_condition_(self) -> bool:
        """
        :return: Whether a filter drops everything this conjunction fails for, in every
            query that uses it.
        """
        return bool(self._parents_) and all(
            isinstance(parent, Filter)
            or (isinstance(parent, AND) and parent._is_filter_condition_)
            for parent in self._parents_
        )

    def _evaluate_operand_(
        self,
        *,
        operand: SymbolicExpression,
        sources: OperationResult,
        truth_without_value: bool = False,
    ) -> Iterable[OperationResult]:
        """
        Overrides :meth:`LogicalBinaryOperator._evaluate_operand_`: bindings the operand
        has no value for are left out where a filter would drop them.
        """
        if self._is_filter_condition_:
            return self._evaluate_child_as_condition_(child=operand, sources=sources)
        return super()._evaluate_operand_(
            operand=operand, sources=sources, truth_without_value=truth_without_value
        )

    def _evaluate__(
        self,
        *,
        sources: OperationResult,
    ) -> Iterable[OperationResult]:

        yielded: bool = False
        for left_value in self._evaluate_operand_(operand=self.left, sources=sources):
            yielded = True
            if left_value.is_false:
                yield self._build_operation_result_with_truth_(
                    truth=False, bindings=left_value.bindings, child_result=left_value
                )
            else:
                yield from self.evaluate_right(sources=left_value)
        if not yielded:
            # Negation as failure: no variable value satisfied the condition. So the whole condition is False.
            yield self._build_operation_result_with_truth_(
                truth=False, bindings=sources.bindings, child_result=sources
            )


@dataclass(kw_only=True, eq=False, repr=False)
class OR(LogicalBinaryOperator):
    """
    A logical OR operator that evaluates the right operand only when the left operand
    does not hold.

    It is like an 'ElseIf`.
    """

    def _state_fields_to_generate_(
        self, *, generation: UnstatedFieldGeneration
    ) -> None:
        """
        Unlike :meth:`HasExpression._state_fields_to_generate_`, every alternative
        states its fields.
        """
        self.left._state_fields_to_generate_(generation=generation)
        self.right._state_fields_to_generate_(generation=generation)

    def evaluate_left(self, *, sources: OperationResult) -> Iterable[OperationResult]:
        """
        Evaluate the left operand.

        :param sources: The current OperationResult to use during evaluation.
        :return: The new bindings after evaluating the left operand.
        """
        return self._evaluate_operand_(operand=self.left, sources=sources)

    def _evaluate__(
        self,
        *,
        sources: OperationResult,
    ) -> Iterable[OperationResult]:
        """
        Evaluate the left operand, if it is False, then evaluate the right operand.

        :param sources: The current OperationResult to use for evaluation.
        :return: The new bindings after evaluating the left operand (and possibly right
            operand).
        """
        yielded: bool = False
        for left_value in self.evaluate_left(sources=sources):
            yielded = True
            if left_value.is_false:
                yield from self.evaluate_right(sources=left_value)
            else:
                yield self._build_operation_result_with_truth_(
                    truth=True, bindings=left_value.bindings, child_result=left_value
                )
        if not yielded:
            # Negation as failure: no variable value satisfied the condition. So the whole condition is False.
            yield self._build_operation_result_with_truth_(
                truth=False, bindings=sources.bindings, child_result=sources
            )


@dataclass(kw_only=True, eq=False, repr=False)
class Implies(OR):
    """
    The implication of a consequent by an antecedent: the disjunction of the negated
    antecedent and the consequent, which is evaluated only where the antecedent holds.
    """

    @classmethod
    def from_operands(
        cls, *, antecedent: SymbolicExpression, consequent: ConditionType
    ) -> Implies:
        """
        :param antecedent: The condition that implies the other one.
        :param consequent: The condition that holds wherever the antecedent does.
        :return: The implication.
        """
        return cls(left=Not(_child_=antecedent), right=consequent)

    def evaluate_left(self, *, sources: OperationResult) -> Iterable[OperationResult]:
        """
        Overrides :meth:`OR.evaluate_left`: an antecedent without a value does not hold,
        so its negation does.
        """
        return self._evaluate_operand_(
            operand=self.left, sources=sources, truth_without_value=True
        )

    @property
    def antecedent(self) -> SymbolicExpression:
        """
        The condition that implies the other one.
        """
        return self.left._child_

    @property
    def consequent(self) -> SymbolicExpression:
        """
        The condition that holds wherever the antecedent does.
        """
        return self.right


def chained_logic(
    operator: type[LogicalBinaryOperator], *conditions: ConditionType
) -> SymbolicExpression:
    """
    A chain of logic operation over multiple conditions, e.g. cond1 | cond2 | cond3.

    :param operator: The symbolic operator to apply between the conditions.
    :param conditions: The conditions to be chained.
    """
    prev_operation = None
    for condition in conditions:
        if prev_operation is None:
            prev_operation = condition
            continue
        prev_operation = operator(left=prev_operation, right=condition)
    if not isinstance(prev_operation, SymbolicExpression):
        prev_operation = Literal(_value_=True)
    return prev_operation


def flatten_operands(
    expr: SymbolicExpression, operator_type: type[BinaryExpression]
) -> list:
    """
    Recursively flatten a homogeneous binary chain into a flat operand list.

    ``flatten_operands(AND(left=AND(left=a, right=b), right=c), AND)`` yields ``[a, b,
    c]``.  A node that is not an instance of *operator_type* is returned as a single-
    element list.

    :param expr: Root of the expression tree to flatten.
    :param operator_type: The binary operator class whose chains to flatten (e.g.
        :class:`AND`, :class:`OR`).
    :return: Flat list of operand expressions.
    """
    if not isinstance(expr, operator_type):
        return [expr]
    return flatten_operands(expr.left, operator_type) + flatten_operands(
        expr.right, operator_type
    )
