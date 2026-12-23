"""
This module defines the core logical operators for the Entity Query Language.

It contains implementations of basic logical operations like AND, OR, and NOT.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from typing_extensions import Iterable, Optional, TYPE_CHECKING

from krrood.entity_query_language.core.base_expressions import (
    TruthValuedExpression,
    TruthValueOperator,
    UnaryExpression,
    OperationResult,
    BinaryExpression,
    Filter,
    SymbolicExpression,
)
from krrood.entity_query_language.core.variable import Literal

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
    def _unknown_counts_as_false_(self) -> bool:
        """
        Whether every query that uses this operator only asks if it is true, so that
        unknown makes no difference to false.
        """
        return bool(self._parents_) and all(
            isinstance(parent, Filter)
            or (
                isinstance(parent, LogicalOperator) and parent._unknown_counts_as_false_
            )
            for parent in self._parents_
        )


@dataclass(kw_only=True, eq=False, repr=False)
class Not(LogicalOperator, UnaryExpression):
    """
    The logical negation of a symbolic expression.

    Its truth value is the opposite of its child's truth value. This is used when you
    want bindings that satisfy the negated condition (i.e., that doesn't satisfy the
    original condition). The negation of an unknown condition is unknown.
    """

    @property
    def _unknown_counts_as_false_(self) -> bool:
        """
        Overrides :attr:`LogicalOperator._unknown_counts_as_false_`: a negation holds
        where its operand is false, and not where it is unknown.
        """
        return False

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
                truth=(
                    child_result.truth
                    if child_result.is_unknown
                    else child_result.is_false
                ),
                bindings=child_result.bindings,
                child_result=child_result,
            )


@dataclass(kw_only=True, eq=False, repr=False)
class LogicalBinaryOperator(LogicalOperator, BinaryExpression, ABC):
    """
    Abstract base class for logical operators that take two operands (i.e. have two
    children) only.
    """


@dataclass(kw_only=True, eq=False, repr=False)
class LogicalConnective(LogicalBinaryOperator, ABC):
    """
    A conjunction or a disjunction, in three-valued logic: the truth of one operand that
    decides the connective decides it whatever the other is, and otherwise it is unknown
    if an operand is.
    """

    @property
    @abstractmethod
    def _deciding_truth_(self) -> bool:
        """
        The truth of an operand that is the truth of the connective whatever the other
        operand is.
        """

    def _is_decided_by_left_(self, *, left_value: OperationResult) -> bool:
        """
        :param left_value: A result of the left operand.
        :return: Whether the right operand is left unevaluated for it.
        """
        return left_value.truth is self._deciding_truth_

    def _evaluate__(
        self,
        *,
        sources: OperationResult,
    ) -> Iterable[OperationResult]:
        """
        Evaluate the left operand, then the right one where the left does not decide.
        """
        yielded: bool = False
        for left_value in self._evaluate_child_as_condition_(
            child=self.left, sources=sources
        ):
            yielded = True
            if self._is_decided_by_left_(left_value=left_value):
                yield self._build_operation_result_with_truth_(
                    truth=left_value.truth,
                    bindings=left_value.bindings,
                    child_result=left_value,
                )
            else:
                yield from self.evaluate_right(sources=left_value)
        if not yielded:
            # Negation as failure: a variable of the condition ranges over no value at all.
            yield self._build_operation_result_with_truth_(
                truth=False, bindings=sources.bindings, child_result=sources
            )

    def evaluate_right(self, *, sources: OperationResult) -> Iterable[OperationResult]:
        """
        Evaluate the right operand.

        :param sources: The result of the left operand, which does not decide.
        :return: The results of the connective for it.
        """
        for right_value in self._evaluate_child_as_condition_(
            child=self.right, sources=sources
        ):
            truth = right_value.truth
            if sources.is_unknown and truth is not self._deciding_truth_:
                truth = sources.truth
            yield self._build_operation_result_with_truth_(
                truth=truth, bindings=right_value.bindings, child_result=right_value
            )


@dataclass(kw_only=True, eq=False, repr=False)
class AND(LogicalConnective):
    """
    A symbolic AND operation that can be used to combine multiple symbolic expressions.
    """

    @property
    def _deciding_truth_(self) -> bool:
        return False

    def _is_decided_by_left_(self, *, left_value: OperationResult) -> bool:
        """
        Extends :meth:`LogicalConnective._is_decided_by_left_`: a filter drops an
        unknown conjunction as it drops a false one, so the right operand is not
        evaluated there.
        """
        return super()._is_decided_by_left_(left_value=left_value) or (
            left_value.is_unknown and self._unknown_counts_as_false_
        )


@dataclass(kw_only=True, eq=False, repr=False)
class OR(LogicalConnective):
    """
    A logical OR operator that evaluates the right operand only when the left operand
    does not hold.

    It is like an 'ElseIf`.
    """

    @property
    def _deciding_truth_(self) -> bool:
        return True

    def _state_fields_to_generate_(
        self, *, generation: UnstatedFieldGeneration
    ) -> None:
        """
        Unlike :meth:`HasExpression._state_fields_to_generate_`, every alternative
        states its fields.
        """
        self.left._state_fields_to_generate_(generation=generation)
        self.right._state_fields_to_generate_(generation=generation)


@dataclass(kw_only=True, eq=False, repr=False)
class Implies(OR):
    """
    The implication of a consequent by an antecedent: the disjunction of the negated
    antecedent and the consequent, which is not evaluated where the antecedent is false.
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
