"""
Conditional EQL operator constructs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing_extensions import Any, Iterator

from krrood.entity_query_language.core.base_expressions import (
    OperationResult,
    Selectable,
    SymbolicExpression,
    TruthValueOperator,
)
from krrood.entity_query_language.exceptions import NoChildToReplace


@dataclass(kw_only=True, eq=False)
class CaseWhen(TruthValueOperator, Selectable):
    """
    Represents a conditional expression: CASE WHEN condition THEN value ELSE else_value END.

    Supports both local Python evaluation and SQL translation via the EQL translator.

    .. code-block:: python

        action = variable(MoveAction, domain=[])
        query = an(set_of(
            min(case_when(action.polymorphic_type == 'PickUpActionDAO', action.database_id))
        ))
    """

    condition: SymbolicExpression
    """
    The condition to evaluate.
    """

    then_value: SymbolicExpression
    """
    The value returned if the condition is true.
    """

    else_value: SymbolicExpression | None = None
    """
    The value returned if the condition is false.

    Without one, a false condition gives ``None``.
    """

    def __post_init__(self) -> None:
        """
        Turns plain values given for the operands into expressions, and takes the type
        of the value for a true condition.
        """
        if self.else_value is not None:
            self.condition, self.then_value, self.else_value = self._update_children_(
                self.condition, self.then_value, self.else_value
            )
        else:
            self.condition, self.then_value = self._update_children_(
                self.condition, self.then_value
            )
        if isinstance(self.then_value, Selectable):
            self._type_ = self.then_value._type_
        super().__post_init__()

    def _replace_child_field_(self, *, old_child: Any, new_child: Any) -> None:
        """
        Replace every operand that holds *old* with *new*.
        """
        operands = (self.condition, self.then_value, self.else_value)
        if all(
            operand is None or operand._id_ != old_child._id_ for operand in operands
        ):
            raise NoChildToReplace(
                expression=self, old_child=old_child, new_child=new_child
            )
        if self.condition._id_ == old_child._id_:
            self.condition = new_child
        if self.then_value._id_ == old_child._id_:
            self.then_value = new_child
        if self.else_value is not None and self.else_value._id_ == old_child._id_:
            self.else_value = new_child

    @property
    def _name_(self) -> str:
        """
        :return: The name of the function that builds this expression.
        """
        return "case_when"

    def _uses_truth_value_of_(self, *, child: SymbolicExpression) -> bool:
        """
        Extends :meth:`TruthValueOperator._uses_truth_value_of_`: only the condition is
        true or false, the two branches are values.
        """
        return child._id_ == self.condition._id_

    def _evaluate__(self, *, sources: OperationResult) -> Iterator[OperationResult]:
        for condition_result in self._evaluate_child_as_condition_(
            child=self.condition, sources=sources
        ):
            branch = self.then_value if condition_result.is_true else self.else_value
            if branch is None:
                yield self._branch_result_(value=None, child_result=condition_result)
                continue
            for branch_result in branch._evaluate_(sources=condition_result):
                yield self._branch_result_(
                    value=branch._process_result_(result=branch_result),
                    child_result=branch_result,
                )

    def _branch_result_(
        self, *, value: Any, child_result: OperationResult
    ) -> OperationResult:
        """
        :param value: The value of the selected branch.
        :param child_result: The result this one is derived from.
        :return: The result binding the value to this expression.
        """
        return self._build_operation_result_(
            bindings=child_result.bindings | {self._id_: value},
            child_result=child_result,
        )
