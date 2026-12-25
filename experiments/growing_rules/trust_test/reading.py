"""
Reads conditions and small functions, so that a program can reason about them.

Plain Python and the condition language of the EQL rules are read by the same code.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field, replace
from enum import Enum

from random_events.interval import (
    Interval,
    closed_open,
    open,
    open_closed,
    reals,
    singleton,
)
from typing_extensions import Any, Self

from exceptions import NotReadableError
from failures import Colour, Ending, ObjectKind, Plan
from krrood.entity_query_language.rdr.condition_language import Connective
from possible_failures import (
    AllOf,
    AllowedMembers,
    AllowedNumbers,
    AllowedValues,
    AnyOf,
    AttributeCondition,
    Condition,
    read_vocabulary,
)

# %% one condition


@dataclass(kw_only=True)
class ConditionReader:
    """
    Reads the text of a condition on a failure.
    """

    failure_name: str
    """
    What the failure is called in the text.
    """

    known_names: dict[str, ast.expr] = field(default_factory=dict)
    """
    What was stored under a name before, for Python functions.
    """

    missing_differs: bool = True
    """
    Whether a missing value is unequal to a number, as in Python; in the condition
    language no comparison with a missing value is true.
    """

    def read(self, *, node: ast.expr) -> Condition:
        """
        :param node: An expression that is used as a condition.
        :return: When it is true.
        :raises NotReadableError: When that cannot be told.
        """
        match node:
            case ast.Constant(value=bool() as value):
                return AllOf() if value else AnyOf()
            case ast.Name(id=name) if name in self.known_names:
                return self.read(node=self.known_names[name])
            case ast.BoolOp(op=ast.And(), values=parts):
                return AllOf(parts=tuple(self.read(node=part) for part in parts))
            case ast.BoolOp(op=ast.Or(), values=parts):
                return AnyOf(parts=tuple(self.read(node=part) for part in parts))
            case ast.UnaryOp(op=ast.Not(), operand=part):
                return self.read(node=part).negated
            case ast.Call(func=ast.Name(id=Connective.AND.value), args=parts):
                return AllOf(parts=tuple(self.read(node=part) for part in parts))
            case ast.Call(func=ast.Name(id=Connective.OR.value), args=parts):
                return AnyOf(parts=tuple(self.read(node=part) for part in parts))
            case ast.Call(func=ast.Name(id=Connective.NOT.value), args=[part]):
                return self.read(node=part).negated
            case ast.Compare(left=left, ops=operators, comparators=rights):
                lefts = [left, *rights[:-1]]
                return AllOf(
                    parts=tuple(
                        self.read_comparison(left=one, operator=operator, right=other)
                        for one, operator, other in zip(lefts, operators, rights)
                    )
                )
        raise NotReadableError(text=ast.unparse(node))

    def read_comparison(
        self, *, left: ast.expr, operator: ast.cmpop, right: ast.expr
    ) -> Condition:
        """
        :param left: The left side.
        :param operator: The comparison.
        :param right: The right side.
        :return: When the comparison is true.
        """
        mirrored = {ast.Lt: ast.Gt, ast.Gt: ast.Lt, ast.LtE: ast.GtE, ast.GtE: ast.LtE}
        left, right = self.resolve(node=left), self.resolve(node=right)
        name = self.find_attribute(node=left)
        if name is None:
            name, right = self.find_attribute(node=right), left
            operator = mirrored.get(type(operator), type(operator))()
        if name is None:
            raise NotReadableError(text=ast.unparse(left))
        negative = isinstance(operator, (ast.NotEq, ast.IsNot, ast.NotIn))
        match operator, right:
            case ast.In() | ast.NotIn(), ast.Tuple() | ast.List() | ast.Set():
                values = [self.read_value(node=element) for element in right.elts]
            case ast.In() | ast.NotIn(), _:
                raise NotReadableError(text=ast.unparse(right))
            case _:
                values = [self.read_value(node=right)]
        conditions = tuple(
            AttributeCondition(
                attribute_name=name,
                allowed=self.allow(name=name, operator=operator, value=value),
            )
            for value in values
        )
        condition = AnyOf(parts=conditions)
        if not negative:
            return condition
        if self.missing_differs or None in values:
            return condition.negated
        is_missing = AttributeCondition(
            attribute_name=name,
            allowed=self.allow(name=name, operator=ast.Eq(), value=None),
        )
        return AllOf(parts=(condition.negated, is_missing.negated))

    def allow(self, *, name: str, operator: ast.cmpop, value: Any) -> AllowedValues:
        """
        :param name: The attribute.
        :param operator: The comparison; one that asks for a difference is read as its
            opposite.
        :param value: What the attribute is compared with.
        :return: The values for which the comparison is true.
        """
        value_type = read_vocabulary().find_attribute(attribute_name=name).value_type
        if issubclass(value_type, Enum):
            members = frozenset({value}) if isinstance(value, value_type) else set()
            return AllowedMembers(
                enumeration=value_type,
                members=frozenset(members),
                may_be_missing=value is None,
            )
        if value is None:
            return AllowedNumbers(interval=Interval(), may_be_missing=True)
        if not isinstance(value, (int, float)):
            return AllowedNumbers(interval=Interval(), may_be_missing=False)
        number, endless = float(value), float("inf")
        match operator:
            case ast.Lt():
                interval = open(-endless, number)
            case ast.LtE():
                interval = open_closed(-endless, number)
            case ast.Gt():
                interval = open(number, endless)
            case ast.GtE():
                interval = closed_open(number, endless)
            case _:
                interval = singleton(number)
        return AllowedNumbers(interval=interval, may_be_missing=False)

    def resolve(self, *, node: ast.expr) -> ast.expr:
        """
        :param node: An expression.
        :return: What was stored under it, or the expression itself.
        """
        while isinstance(node, ast.Name) and node.id in self.known_names:
            node = self.known_names[node.id]
        return node

    def find_attribute(self, *, node: ast.expr) -> str | None:
        """
        :param node: One side of a comparison.
        :return: The attribute of the failure it reads, ``None`` when it reads none.
        """
        match node:
            case ast.Attribute(value=ast.Name(id=self.failure_name), attr=name):
                return name
        return None

    @staticmethod
    def read_value(*, node: ast.expr) -> Any:
        """
        :param node: One side of a comparison.
        :return: The value it stands for.
        """
        enumerations = {kind.__name__: kind for kind in (Colour, Ending, ObjectKind)}
        match node:
            case ast.Constant(value=value):
                return value
            case ast.UnaryOp(op=ast.USub(), operand=ast.Constant(value=value)):
                return -value
            case ast.Attribute(value=ast.Name(id=enumeration), attr=member) if (
                enumeration in enumerations
                and member in enumerations[enumeration].__members__
            ):
                return enumerations[enumeration][member]
        raise NotReadableError(text=ast.unparse(node))


# %% a small Python function


@dataclass(kw_only=True, frozen=True)
class FunctionPath:
    """
    One way through a function.
    """

    conditions: tuple[Condition, ...] = ()
    """
    What is true of a failure that goes this way.
    """

    known_names: dict[str, ast.expr] = field(default_factory=dict)
    """
    What is stored under each name on the way.
    """

    def follow(self, *, condition: Condition) -> Self:
        """
        :param condition: What else has to be true.
        :return: The way on from here.
        """
        return replace(self, conditions=(*self.conditions, condition))


@dataclass(kw_only=True)
class FunctionReader:
    """
    Reads when a Python function without loops returns which plan.
    """

    function: ast.FunctionDef
    """
    The function; its only parameter is the failure.
    """

    @property
    def failure_name(self) -> str:
        """
        What the function calls the failure.
        """
        return self.function.args.args[0].arg

    def read(self) -> dict[Plan, Condition]:
        """
        :return: For every plan it can return, when it does.
        :raises NotReadableError: When that cannot be told.
        """
        found: dict[Plan, list[Condition]] = {}
        self.walk(statements=self.function.body, path=FunctionPath(), found=found)
        return {plan: AnyOf(parts=tuple(ways)) for plan, ways in found.items()}

    def walk(
        self,
        *,
        statements: list[ast.stmt],
        path: FunctionPath,
        found: dict[Plan, list[Condition]],
    ) -> None:
        """
        :param statements: What is still to be done.
        :param path: How the function came here.
        :param found: Gets every way to a plan.
        """
        if not statements:
            return
        first, *others = statements
        reader = ConditionReader(
            failure_name=self.failure_name, known_names=path.known_names
        )
        match first:
            case ast.Expr(value=ast.Constant()) | ast.Pass():
                self.walk(statements=others, path=path, found=found)
            case ast.Assign(targets=[ast.Name(id=name)], value=value):
                known_names = path.known_names | {name: reader.resolve(node=value)}
                self.walk(
                    statements=others,
                    path=replace(path, known_names=known_names),
                    found=found,
                )
            case ast.If(test=test, body=body, orelse=orelse):
                condition = reader.read(node=test)
                for part, chosen in (
                    (condition, body),
                    (condition.negated, orelse),
                ):
                    self.walk(
                        statements=[*chosen, *others],
                        path=path.follow(condition=part),
                        found=found,
                    )
            case ast.Return(value=value):
                self.end(value=value, path=path, reader=reader, found=found)
            case _:
                raise NotReadableError(text=ast.unparse(first))

    def end(
        self,
        *,
        value: ast.expr | None,
        path: FunctionPath,
        reader: ConditionReader,
        found: dict[Plan, list[Condition]],
    ) -> None:
        """
        :param value: What is returned.
        :param path: How the function came here.
        :param reader: Reads conditions at this place.
        :param found: Gets the way when a plan is returned.
        """
        match reader.resolve(node=value) if value else None:
            case None | ast.Constant(value=None):
                return
            case ast.Constant(value=str(name)) if name in Plan.__members__:
                found.setdefault(Plan[name], []).append(AllOf(parts=path.conditions))
            case ast.IfExp(test=test, body=body, orelse=orelse):
                condition = reader.read(node=test)
                for part, chosen in (
                    (condition, body),
                    (condition.negated, orelse),
                ):
                    self.end(
                        value=chosen,
                        path=path.follow(condition=part),
                        reader=reader,
                        found=found,
                    )
            case other:
                raise NotReadableError(text=ast.unparse(other))
