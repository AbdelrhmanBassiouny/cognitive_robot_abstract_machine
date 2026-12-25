"""
Reads conditions and small functions, so that a program can reason about them.

Plain Python and the condition language of the EQL rules are read by the same code.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from copy import deepcopy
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

    called: CalledFunctions | None = None
    """
    The functions a condition may call, for Python.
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
            case ast.IfExp(test=test, body=body, orelse=orelse):
                condition = self.read(node=test)
                return AnyOf(
                    parts=(
                        AllOf(parts=(condition, self.read(node=body))),
                        AllOf(parts=(condition.negated, self.read(node=orelse))),
                    )
                )
            case ast.Call(func=ast.Name(id=name)) if self.called and (
                name in self.called.functions
            ):
                return AnyOf(
                    parts=tuple(
                        AllOf(parts=(*path.conditions, self.read(node=path.returned)))
                        for path in self.called.follow_call(call=node)
                        if path.returned is not None
                    )
                )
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


# %% Python functions


@dataclass(kw_only=True)
class NameReplacer(ast.NodeTransformer):
    """
    Puts what is stored under a name in the place of the name.
    """

    values: dict[str, ast.expr]
    """
    What is stored under each name.
    """

    def visit_Name(self, node: ast.Name) -> ast.expr:
        return self.values.get(node.id, node)

    def replace(self, *, node: ast.expr) -> ast.expr:
        """
        :param node: An expression.
        :return: The same without the names; the expression itself stays as it is.
        """
        return self.visit(deepcopy(node))


@dataclass(kw_only=True, frozen=True)
class FunctionPath:
    """
    One way through a function.
    """

    conditions: tuple[Condition, ...] = ()
    """
    What is true of a failure that goes this way.
    """

    values: dict[str, ast.expr] = field(default_factory=dict)
    """
    What is stored under each name on the way.
    """

    returned: ast.expr | None = None
    """
    What is returned at the end, ``None`` for nothing.
    """

    def replace_names(self, *, node: ast.expr) -> ast.expr:
        """
        :param node: An expression.
        :return: The same without the names that are known here.
        """
        return NameReplacer(values=self.values).replace(node=node)


@dataclass(kw_only=True)
class CalledFunctions:
    """
    Follows functions without loops and everything they call.
    """

    failure_name: str
    """
    What the failure is called in what is returned.
    """

    functions: dict[str, ast.FunctionDef]
    """
    The functions by name.
    """

    constants: dict[str, ast.expr] = field(default_factory=dict)
    """
    What is stored under names outside the functions.
    """

    @property
    def reader(self) -> ConditionReader:
        """
        What reads the conditions on the way.
        """
        return ConditionReader(failure_name=self.failure_name, called=self)

    def read_plans(self, *, name: str) -> dict[Plan, Condition]:
        """
        :param name: The name of a function whose only parameter is the failure.
        :return: For every plan it can return, alone or before a reason, when it does.
        :raises NotReadableError: When that cannot be told.
        """
        failure = ast.Name(id=self.failure_name)
        call = ast.Call(func=ast.Name(id=name), args=[failure], keywords=[])
        found: dict[Plan, list[Condition]] = {}
        for path in self.follow_call(call=call):
            self.end(path=path, found=found)
        return {plan: AnyOf(parts=tuple(ways)) for plan, ways in found.items()}

    def follow_call(self, *, call: ast.Call) -> Iterator[FunctionPath]:
        """
        :param call: A call of one of the functions.
        :return: Every way through it.
        :raises NotReadableError: When it cannot be followed.
        """
        function = self.functions[call.func.id]
        parameters = [parameter.arg for parameter in function.args.args]
        defaults = function.args.defaults
        values = (
            dict(zip(parameters[len(parameters) - len(defaults) :], defaults))
            | dict(zip(parameters, call.args))
            | {keyword.arg: keyword.value for keyword in call.keywords}
        )
        if set(values) != set(parameters):
            raise NotReadableError(text=ast.unparse(call))
        yield from self.walk(
            statements=function.body,
            path=FunctionPath(values=self.constants | values),
        )

    def walk(
        self, *, statements: list[ast.stmt], path: FunctionPath
    ) -> Iterator[FunctionPath]:
        """
        :param statements: What is still to be done.
        :param path: How the function came here.
        :return: Every way from here to an end.
        """
        if not statements:
            yield path
            return
        first, *others = statements
        match first:
            case ast.Expr(value=ast.Constant()) | ast.Pass():
                yield from self.walk(statements=others, path=path)
            case ast.Assign(targets=[ast.Name(id=name)], value=value):
                values = path.values | {name: path.replace_names(node=value)}
                yield from self.walk(
                    statements=others, path=replace(path, values=values)
                )
            case ast.If(test=test, body=body, orelse=orelse):
                condition = self.reader.read(node=path.replace_names(node=test))
                for part, chosen in (
                    (condition, body),
                    (condition.negated, orelse),
                ):
                    yield from self.walk(
                        statements=[*chosen, *others],
                        path=replace(path, conditions=(*path.conditions, part)),
                    )
            case ast.Return(value=value):
                returned = path.replace_names(node=value) if value else None
                yield replace(path, returned=returned)
            case _:
                raise NotReadableError(text=ast.unparse(first))

    def end(self, *, path: FunctionPath, found: dict[Plan, list[Condition]]) -> None:
        """
        :param path: A way to the end of a function.
        :param found: Gets the way when a plan is returned.
        """
        match path.returned:
            case None | ast.Constant(value=None):
                return
            case ast.Constant(value=str(name)) if name in Plan.__members__:
                found.setdefault(Plan[name], []).append(AllOf(parts=path.conditions))
            case ast.Tuple(elts=[plan, _]):
                self.end(path=replace(path, returned=plan), found=found)
            case ast.IfExp(test=test, body=body, orelse=orelse):
                condition = self.reader.read(node=test)
                for part, chosen in (
                    (condition, body),
                    (condition.negated, orelse),
                ):
                    self.end(
                        path=replace(
                            path,
                            conditions=(*path.conditions, part),
                            returned=chosen,
                        ),
                        found=found,
                    )
            case ast.Call(func=ast.Name(id=name)) as call if name in self.functions:
                for way in self.follow_call(call=call):
                    conditions = (*path.conditions, *way.conditions)
                    self.end(path=replace(way, conditions=conditions), found=found)
            case other:
                raise NotReadableError(text=ast.unparse(other))
