"""
Reads what an EQL goal demands by walking through the structure EQL itself holds.

The engine has no such walk: this is what a user has to add to it today.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass, field
from uuid import UUID

import relations
from conditions import (
    Amount,
    AmountCompares,
    Comparison,
    Condition,
    Every,
    Fact,
    FactHolds,
    Known,
    Opposite,
    Relation,
    Some,
    radius_of,
)
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.mapped_variable import Attribute
from krrood.entity_query_language.core.variable import (
    InstantiatedVariable,
    Literal,
    Variable,
)
from krrood.entity_query_language.operators.arithmetic import ArithmeticOperation
from krrood.entity_query_language.operators.comparator import Comparator
from krrood.entity_query_language.operators.core_logical_operators import AND, OR, Not
from krrood.entity_query_language.operators.logical_quantifiers import Exists, ForAll
from read_python import CannotBeRead
from situation import Situation

# %% walking through a condition


@dataclass(kw_only=True)
class EqlReading:
    """
    One walk through an EQL condition.
    """

    start: Situation
    """
    The kitchen it is about, for the sizes of the things.
    """

    chosen: dict[UUID, object] = field(default_factory=dict)
    """
    The object each quantified variable stands for at this point of the walk.
    """

    def condition_of(self, *, expression: object) -> Condition:
        """
        :param expression: An EQL condition or a plain truth value.
        :return: When it holds.
        """
        match expression:
            case bool():
                return Known(truth=expression)
            case Literal():
                return Known(truth=bool(expression._value_))
            case AND():
                return Every(parts=self._operands_(expression=expression, kind=AND))
            case OR():
                return Some(parts=self._operands_(expression=expression, kind=OR))
            case Not():
                return Opposite(
                    condition=self.condition_of(expression=expression._child_)
                )
            case ForAll():
                return Every(parts=self._for_each_object_(quantifier=expression))
            case Exists():
                return Some(parts=self._for_each_object_(quantifier=expression))
            case Comparator():
                return self._comparison_(expression=expression)
            case InstantiatedVariable():
                return FactHolds(fact=self._fact_(expression=expression))
        raise CannotBeRead(reason=f"a condition is of type {type(expression).__name__}")

    def _operands_(
        self, *, expression: AND | OR, kind: type[AND | OR]
    ) -> tuple[Condition, ...]:
        """
        :param expression: A chain of the same connective, which EQL nests to the left.
        :param kind: The connective.
        :return: Its operands in order.
        """
        operands = []
        while isinstance(expression, kind):
            operands.append(self.condition_of(expression=expression.right))
            expression = expression.left
        operands.append(self.condition_of(expression=expression))
        return tuple(reversed(operands))

    def _for_each_object_(
        self, *, quantifier: ForAll | Exists
    ) -> tuple[Condition, ...]:
        """
        :param quantifier: A condition about all or some values of a variable.
        :return: The condition for each of the values.
        """
        variable = quantifier.variable
        if not isinstance(variable, Variable):
            raise CannotBeRead(reason="it quantifies over more than a variable")
        conditions = []
        for value in variable._domain_:
            self.chosen[variable._id_] = value
            conditions.append(self.condition_of(expression=quantifier.condition))
        self.chosen.pop(variable._id_, None)
        return tuple(conditions)

    def _comparison_(self, *, expression: Comparator) -> Condition:
        """
        :param expression: A comparison of two values.
        :return: When it holds.
        """
        left, right = (
            self._value_(expression=side)
            for side in (expression.left, expression.right)
        )
        if not isinstance(left, Amount) and not isinstance(right, Amount):
            return Known(truth=bool(expression.operation(left, right)))
        difference = _as_amount(value=left).plus(
            other=_as_amount(value=right).scaled(factor=-1.0)
        )
        if expression.operation is operator.ne:
            equal = AmountCompares(amount=difference, comparison=Comparison.EQUAL)
            return Opposite(condition=equal)
        known = {
            operator.lt: Comparison.BELOW,
            operator.le: Comparison.AT_MOST,
            operator.gt: Comparison.ABOVE,
            operator.ge: Comparison.AT_LEAST,
            operator.eq: Comparison.EQUAL,
        }
        if expression.operation not in known:
            raise CannotBeRead(reason=f"it compares with {expression.operation}")
        return AmountCompares(amount=difference, comparison=known[expression.operation])

    def _value_(self, *, expression: SymbolicExpression) -> object:
        """
        :param expression: What stands for an object or a number.
        :return: The object, or the number as an amount.
        """
        match expression:
            case Literal():
                return expression._value_
            case Variable() if expression._id_ in self.chosen:
                return self.chosen[expression._id_]
            case InstantiatedVariable():
                fact = self._fact_(expression=expression)
                if fact.relation is Relation.RADIUS:
                    return radius_of(thing=fact.subject, start=self.start)
                return Amount(shares=((fact, 1.0),))
            case ArithmeticOperation():
                return self._calculation_(expression=expression)
            case Attribute() if expression._attribute_name_ == "name":
                return self._value_(expression=expression._child_).name
        raise CannotBeRead(reason=f"a value is of type {type(expression).__name__}")

    def _calculation_(self, *, expression: ArithmeticOperation) -> object:
        """
        :param expression: A calculation with two operands.
        :return: Its outcome as an amount.
        """
        left, right = (
            _as_amount(value=self._value_(expression=side))
            for side in (expression.left, expression.right)
        )
        match expression.math_operator.symbol:
            case "+":
                return left.plus(other=right)
            case "-":
                return left.plus(other=right.scaled(factor=-1.0))
            case "*" if not left.shares:
                return right.scaled(factor=left.constant)
            case "*" if not right.shares:
                return left.scaled(factor=right.constant)
            case "/" if not right.shares:
                return left.scaled(factor=1 / right.constant)
        raise CannotBeRead(reason="it calculates with two measured numbers")

    def _fact_(self, *, expression: InstantiatedVariable) -> Fact:
        """
        :param expression: A relation applied to objects.
        :return: The fact it asks for.
        """
        given = {
            name: self._value_(expression=child)
            for name, child in expression._child_variables_.items()
        }
        return fact_asked(asked=expression._factory_, given=given)


# %% the facts behind relations


def fact_asked(*, asked: type, given: dict[str, object]) -> Fact:
    """
    :param asked: The class of a relation.
    :param given: What it is applied to, by the names of its parameters.
    :return: The fact it asks for.
    """
    if asked is relations.Opening:
        place = relations.name_of(given["place"])
        door = given.get("door", "")
        return Fact(relation=Relation.OPENING, subject=place, other=door)
    subject = relations.name_of(given["thing"])
    if asked is relations.SingleThingMeasure:
        relation = {
            relations.Measure.HEIGHT: Relation.HEIGHT,
            relations.Measure.TILT: Relation.TILT,
            relations.Measure.MOVED: Relation.MOVED,
            relations.Measure.RADIUS: Relation.RADIUS,
        }[given["measure"]]
        return Fact(relation=relation, subject=subject)
    relation = {
        relations.IsTouching: Relation.IS_TOUCHING,
        relations.IsInside: Relation.IS_INSIDE,
        relations.Gap: Relation.GAP,
        relations.CentreDistance: Relation.CENTRE_DISTANCE,
    }.get(asked)
    if relation is None:
        raise CannotBeRead(reason=f"it asks for {asked}")
    other = given["place" if relation is Relation.IS_INSIDE else "other"]
    return Fact(relation=relation, subject=subject, other=relations.name_of(other))


# %% helpers for numbers


def _as_amount(*, value: object) -> Amount:
    """
    :param value: A number or an amount.
    :return: It as an amount.
    """
    return value if isinstance(value, Amount) else Amount(constant=float(value))
