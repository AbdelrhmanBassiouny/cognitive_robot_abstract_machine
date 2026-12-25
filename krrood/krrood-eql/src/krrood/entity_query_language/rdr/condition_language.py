"""
The part of EQL a program may write a rule's condition in, read from text.

The text is taken apart with :mod:`ast` and built into an EQL expression node by node.
It is never run, so a condition can read the attributes of :class:`CaseVocabulary` and
nothing else.
"""

from __future__ import annotations

import ast
import operator
from dataclasses import dataclass
from enum import Enum, StrEnum
from numbers import Real
from types import NoneType

from typing_extensions import Any, Callable, Iterable, Self

from krrood.class_diagrams.utils import get_type_hints_of_object
from krrood.code_generation.ast_helpers import ast_unparse_expression
from krrood.code_generation.source_emission import (
    SourceEmissionContext,
    ValueSourceEmitter,
)
from krrood.entity_query_language.core.base_expressions import SymbolicExpression
from krrood.entity_query_language.core.mapped_variable import CanBehaveLikeAVariable
from krrood.entity_query_language.core.variable import Variable
from krrood.entity_query_language.factories import and_, not_, or_
from krrood.entity_query_language.rdr.answer_vocabulary import NamespaceName
from krrood.entity_query_language.rdr.conclusion_domain import (
    ConclusionDomain,
    resolve_conclusion_domain,
)
from krrood.entity_query_language.rdr.exceptions import (
    CalculationWithoutAttribute,
    ConditionNotReadable,
    ConditionTooLong,
    ConstructNotAllowed,
    NumberTooLarge,
    UnknownAttribute,
    UnknownValue,
    UnknownWithheldAttribute,
    ValuesNotComparable,
)
from krrood.entity_query_language.source_emission import (
    ConditionEmissionContext,
    ConditionSourceEmitter,
)
from krrood.entity_query_language.verbalization.fragments.source_reference import (
    SourceReference,
)
from krrood.entity_query_language.verbalization.rendering.source_documentation import (
    attribute_documentation,
)

# %% what a condition may read


@dataclass(kw_only=True, frozen=True)
class CaseAttribute:
    """
    An attribute of a case that a condition may read.
    """

    attribute_name: str
    """
    The name a condition reads it by.
    """

    domain: ConclusionDomain
    """
    The values it can take.
    """

    meaning: str | None
    """
    What it tells about the case in words, or ``None`` when the case type does not say.
    """

    @property
    def value_type(self) -> type:
        """
        The type of its values, leaving out ``None``.
        """
        return self.domain.expected_types[0]

    @property
    def may_be_missing(self) -> bool:
        """
        Whether a case can have no value for it, which is then ``None``.
        """
        return self.domain.allows_none


@dataclass(kw_only=True, frozen=True)
class CaseVocabulary:
    """
    The names and values a condition may use.
    """

    attributes: tuple[CaseAttribute, ...]
    """
    The attributes a condition may read, in the order the case type declares them.
    """

    @classmethod
    def from_case_type(
        cls, *, case_type: type, withheld_attribute_names: Iterable[str]
    ) -> Self:
        """
        Collect every attribute of a case type that holds a number, a truth value, a
        text or an enum member.

        :param case_type: The dataclass the cases are instances of.
        :param withheld_attribute_names: The attributes a condition may not read, the
            one the rules conclude on among them.
        :return: The vocabulary.
        :raises UnknownWithheldAttribute: When a withheld attribute does not exist.
        """
        withheld = set(withheld_attribute_names)
        known_names = list(get_type_hints_of_object(case_type))
        for attribute_name in withheld.difference(known_names):
            raise UnknownWithheldAttribute(
                attribute_name=attribute_name, known_names=known_names
            )
        return cls(
            attributes=tuple(
                CaseAttribute(
                    attribute_name=attribute_name,
                    domain=domain,
                    meaning=attribute_documentation(
                        source_reference=SourceReference(
                            owner_type=case_type, attribute=attribute_name
                        )
                    ),
                )
                for attribute_name in known_names
                if attribute_name not in withheld
                for domain in [resolve_conclusion_domain(case_type, attribute_name)]
                if cls._can_be_compared(domain=domain)
            )
        )

    @staticmethod
    def _can_be_compared(*, domain: ConclusionDomain) -> bool:
        """
        :param domain: The values an attribute can take.
        :return: Whether they are all of one type a condition can compare.
        """
        return len(domain.expected_types) == 1 and issubclass(
            domain.expected_types[0], (Real, str, Enum)
        )

    @property
    def attribute_names(self) -> list[str]:
        """
        The names of the attributes a condition may read.
        """
        return [attribute.attribute_name for attribute in self.attributes]

    @property
    def enumerations(self) -> dict[str, type[Enum]]:
        """
        The enums whose members a condition may name, by the name of the enum.
        """
        return {
            attribute.value_type.__name__: attribute.value_type
            for attribute in self.attributes
            if issubclass(attribute.value_type, Enum)
        }

    @property
    def value_names(self) -> list[str]:
        """
        The enum members a condition may name, as they are written in it.
        """
        return [
            f"{enum_name}.{member_name}"
            for enum_name, enumeration in self.enumerations.items()
            for member_name in enumeration.__members__
        ]

    def find_attribute(self, *, attribute_name: str) -> CaseAttribute:
        """
        :param attribute_name: The name of an attribute.
        :return: The attribute.
        :raises UnknownAttribute: When a condition may not read it.
        """
        for attribute in self.attributes:
            if attribute.attribute_name == attribute_name:
                return attribute
        raise UnknownAttribute(
            attribute_name=attribute_name, known_names=self.attribute_names
        )


# %% the words of the language


class Connective(StrEnum):
    """
    The functions that join conditions, by the name they are called by.
    """

    AND = and_.__name__
    """
    Holds when all of its conditions hold.
    """

    OR = or_.__name__
    """
    Holds when at least one of its conditions holds.
    """

    NOT = not_.__name__
    """
    Holds when its one condition does not hold.
    """

    @property
    def factory(self) -> Callable[..., SymbolicExpression]:
        """
        The function of :mod:`~krrood.entity_query_language.factories` it stands for.
        """
        return {Connective.AND: and_, Connective.OR: or_, Connective.NOT: not_}[self]


# %% writing a condition


@dataclass(kw_only=True, frozen=True)
class ConditionWriter:
    """
    Writes conditions and values as :class:`ConditionParser` reads them.
    """

    case_variable: Variable
    """
    The variable the conditions are built over.
    """

    def write_condition(self, *, condition: SymbolicExpression) -> str:
        """
        :param condition: A condition over the case variable.
        :return: The condition as text.
        """
        return ast_unparse_expression(
            ConditionSourceEmitter.emit_source(
                subject=condition,
                context=ConditionEmissionContext(
                    variable_names_by_id={
                        self.case_variable._id_: NamespaceName.CASE_VARIABLE.value
                    }
                ),
            )
        )

    def write_value(self, *, value: Any) -> str:
        """
        :param value: A value an attribute of a case can have.
        :return: The value as text.
        """
        return ast_unparse_expression(
            ValueSourceEmitter.emit_source(
                subject=value, context=SourceEmissionContext()
            )
        )


# %% reading a condition


@dataclass(kw_only=True, frozen=True)
class Operand:
    """
    One side of a comparison.
    """

    expression: Any
    """
    The EQL expression, or the plain value when no attribute is read.
    """

    value_type: type
    """
    The type of its value.
    """

    attributes: tuple[CaseAttribute, ...] = ()
    """
    The attributes it reads.
    """

    calculation_count: int = 0
    """
    How many calculations it consists of.
    """

    @property
    def is_number(self) -> bool:
        """
        Whether it can be ordered and calculated with.
        """
        return issubclass(self.value_type, Real) and not issubclass(
            self.value_type, (bool, Enum)
        )


@dataclass(kw_only=True)
class ConditionParser:
    """
    Builds the EQL condition a text describes.

    A comparison that reads an attribute without a value does not hold, and its negation
    does. The built condition says so itself, by asking first whether the value is
    there.
    """

    case_variable: CanBehaveLikeAVariable
    """
    The variable the condition is built over.
    """

    vocabulary: CaseVocabulary
    """
    The names and values the text may use.
    """

    greatest_length: int = 2000
    """
    The number of characters a text may have.
    """

    greatest_comparison_count: int = 20
    """
    The number of comparisons a condition may have.
    """

    greatest_calculation_count: int = 8
    """
    The number of calculations one side of a comparison may have.
    """

    greatest_number: float = 1e12
    """
    The size a number in the text may have, leaving its sign out.
    """

    greatest_depth: int = 100
    """
    How deep the parts of a text may be nested.
    """

    @property
    def equalities(self) -> dict[type[ast.cmpop], Callable[[Any, Any], Any]]:
        """
        The comparisons that need no order among the values, by their operator.
        """
        return {ast.Eq: operator.eq, ast.NotEq: operator.ne}

    @property
    def comparisons(self) -> dict[type[ast.cmpop], Callable[[Any, Any], Any]]:
        """
        All comparisons, by their operator.
        """
        return self.equalities | {
            ast.Lt: operator.lt,
            ast.LtE: operator.le,
            ast.Gt: operator.gt,
            ast.GtE: operator.ge,
        }

    @property
    def calculations(self) -> dict[type[ast.operator], Callable[[Any, Any], Any]]:
        """
        The calculations with two numbers, by their operator.
        """
        return {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}

    def parse(self, *, text: str) -> SymbolicExpression:
        """
        :param text: A condition, such as ``case_variable.load > 3``.
        :return: The condition as an EQL expression.
        :raises ConditionLanguageError: When the text is not a condition of this language.
        """
        if len(text) > self.greatest_length:
            raise ConditionTooLong(
                measured="characters", count=len(text), limit=self.greatest_length
            )
        try:
            tree = ast.parse(text.strip(), mode="eval")
        except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
            raise ConditionNotReadable(problem=str(error)) from error
        self._check_depth(tree=tree)
        comparison_count = sum(isinstance(node, ast.Compare) for node in ast.walk(tree))
        if comparison_count > self.greatest_comparison_count:
            raise ConditionTooLong(
                measured="comparisons",
                count=comparison_count,
                limit=self.greatest_comparison_count,
            )
        return self._read_condition(node=tree.body)

    def _check_depth(self, *, tree: ast.AST) -> None:
        """
        :param tree: A text that was taken apart.
        :raises ConditionTooLong: When its parts are nested too deeply to be read.
        """
        level, depth = [tree], 0
        while level:
            depth += 1
            if depth > self.greatest_depth:
                raise ConditionTooLong(
                    measured="parts inside one another",
                    count=depth,
                    limit=self.greatest_depth,
                )
            level = [child for node in level for child in ast.iter_child_nodes(node)]

    # %% conditions

    def _read_condition(self, *, node: ast.expr) -> SymbolicExpression:
        """
        :param node: The part of the text that has to be a condition.
        :return: The condition.
        """
        match node:
            case ast.Call(
                func=ast.Name(id=Connective.NOT.value), args=[part], keywords=[]
            ):
                return not_(self._read_condition(node=part))
            case ast.Call(
                func=ast.Name(id=(Connective.AND.value | Connective.OR.value) as name),
                args=[_, _, *_] as parts,
                keywords=[],
            ):
                return Connective(name).factory(
                    *(self._read_condition(node=part) for part in parts)
                )
            case ast.Compare(ops=[_], comparators=[_]):
                return self._read_comparison(node=node)
            case ast.Attribute():
                return self._read_truth_value(node=node)
            case _:
                raise ConstructNotAllowed(construct=ast.unparse(node))

    def _read_truth_value(self, *, node: ast.Attribute) -> SymbolicExpression:
        """
        :param node: An attribute that is a condition by itself.
        :return: The condition that the attribute is true.
        """
        operand = self._read_operand(node=node)
        if operand.value_type is not bool:
            raise ConstructNotAllowed(construct=ast.unparse(node))
        return self._compare(
            comparison=operator.eq,
            left=operand,
            right=Operand(expression=True, value_type=bool),
        )

    def _read_comparison(self, *, node: ast.Compare) -> SymbolicExpression:
        """
        :param node: A comparison of two values.
        :return: The condition that the comparison holds.
        """
        [operator_node], [right_node] = node.ops, node.comparators
        if type(operator_node) not in self.comparisons:
            raise ConstructNotAllowed(construct=ast.unparse(node))
        left = self._read_operand(node=node.left)
        right = self._read_operand(node=right_node)
        if not self._are_comparable(
            left=left,
            right=right,
            needs_no_order=type(operator_node) in self.equalities,
        ):
            raise ValuesNotComparable(
                comparison=ast.unparse(node),
                left_type=left.value_type,
                right_type=right.value_type,
            )
        return self._compare(
            comparison=self.comparisons[type(operator_node)], left=left, right=right
        )

    @staticmethod
    def _are_comparable(*, left: Operand, right: Operand, needs_no_order: bool) -> bool:
        """
        :param left: The left side.
        :param right: The right side.
        :param needs_no_order: Whether the comparison only asks if both are equal.
        :return: Whether the comparison says something about a case.
        """
        attributes = left.attributes + right.attributes
        if not attributes:
            return False
        if left.is_number and right.is_number:
            return True
        if not needs_no_order:
            return False
        if NoneType in (left.value_type, right.value_type):
            return (
                len(attributes) == 1
                and attributes[0].may_be_missing
                and left.calculation_count == right.calculation_count == 0
            )
        return left.value_type is right.value_type

    def _compare(
        self,
        *,
        comparison: Callable[[Any, Any], Any],
        left: Operand,
        right: Operand,
    ) -> SymbolicExpression:
        """
        :param comparison: The comparison.
        :param left: The left side.
        :param right: The right side.
        :return: The condition that the comparison holds and no value it needs is missing.
        """
        compared = comparison(left.expression, right.expression)
        if NoneType in (left.value_type, right.value_type):
            return compared
        optional_names = {
            attribute.attribute_name: None
            for attribute in left.attributes + right.attributes
            if attribute.may_be_missing
        }
        return and_(
            *(
                operator.ne(getattr(self.case_variable, attribute_name), None)
                for attribute_name in optional_names
            ),
            compared,
        )

    # %% values

    def _read_operand(self, *, node: ast.expr) -> Operand:
        """
        :param node: The part of the text that has to be a value.
        :return: The value.
        """
        match node:
            case ast.Constant(value=None | bool() | str() as value):
                return Operand(expression=value, value_type=type(value))
            case ast.Constant(value=int() | float() as value):
                return self._read_number(node=node, value=value)
            case ast.UnaryOp(op=ast.USub(), operand=ast.Constant() as number_node):
                number = self._read_operand(node=number_node)
                if number.is_number:
                    return self._read_number(node=node, value=-number.expression)
            case ast.Attribute(value=ast.Name(id=NamespaceName.CASE_VARIABLE.value)):
                attribute = self.vocabulary.find_attribute(attribute_name=node.attr)
                return Operand(
                    expression=getattr(self.case_variable, node.attr),
                    value_type=attribute.value_type,
                    attributes=(attribute,),
                )
            case ast.Attribute(value=ast.Name(id=enum_name)):
                return self._read_enum_member(
                    enum_name=enum_name, member_name=node.attr
                )
            case ast.BinOp(op=operator_node) if (
                type(operator_node) in self.calculations
            ):
                return self._read_calculation(node=node)
        raise ConstructNotAllowed(construct=ast.unparse(node))

    def _read_number(self, *, node: ast.expr, value: int | float) -> Operand:
        """
        :param node: The part of the text the number was read from.
        :param value: The number.
        :return: The number as a value.
        """
        if abs(value) > self.greatest_number:
            raise NumberTooLarge(
                construct=ast.unparse(node), limit=self.greatest_number
            )
        return Operand(expression=value, value_type=type(value))

    def _read_enum_member(self, *, enum_name: str, member_name: str) -> Operand:
        """
        :param enum_name: The name of an enum.
        :param member_name: The name of a member.
        :return: The member.
        """
        enumeration = self.vocabulary.enumerations.get(enum_name)
        if enumeration is None or member_name not in enumeration.__members__:
            raise UnknownValue(
                value_name=f"{enum_name}.{member_name}",
                known_names=self.vocabulary.value_names,
            )
        return Operand(expression=enumeration[member_name], value_type=enumeration)

    def _read_calculation(self, *, node: ast.BinOp) -> Operand:
        """
        :param node: A calculation with two numbers.
        :return: Its result.
        """
        left = self._read_operand(node=node.left)
        right = self._read_operand(node=node.right)
        calculation_count = left.calculation_count + right.calculation_count + 1
        attributes = left.attributes + right.attributes
        if not (left.is_number and right.is_number):
            raise ConstructNotAllowed(construct=ast.unparse(node))
        if not attributes:
            raise CalculationWithoutAttribute(construct=ast.unparse(node))
        if calculation_count > self.greatest_calculation_count:
            raise ConditionTooLong(
                measured="calculations on one side of a comparison",
                count=calculation_count,
                limit=self.greatest_calculation_count,
            )
        calculate = self.calculations[type(node.op)]
        return Operand(
            expression=calculate(left.expression, right.expression),
            value_type=float,
            attributes=attributes,
            calculation_count=calculation_count,
        )
