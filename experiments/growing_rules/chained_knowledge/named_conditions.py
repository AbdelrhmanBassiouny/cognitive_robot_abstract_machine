"""
Conditions that also ask for a named conclusion or for what an object bears.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import StrEnum

from typing_extensions import Any

from exceptions import NotReadableError
from failures import Failure
from possible_failures import AllowedValues, Condition
from reading import ConditionReader
from statements import CodeWord

# %% what an entry can conclude beside a name


class Topic(StrEnum):
    """
    What an entry can conclude beside a name.
    """

    PLAN = "plan"
    """
    What to do.
    """

    BEARS_HARDER = "bears_harder"
    """
    Whether the object bears the harder squeeze or pull.
    """


# %% asking for a conclusion


@dataclass(kw_only=True, frozen=True)
class NamedCondition(Condition):
    """
    Something was concluded of the failure.
    """

    name: str
    """
    A name or :attr:`Topic.BEARS_HARDER`.
    """

    value: bool
    """
    What has to be concluded; a name can only be asked for, never for its absence.
    """

    @property
    def negated(self) -> Condition:
        raise NotReadableError(text=f"not {self.name}")

    @property
    def attribute_names(self) -> set[str]:
        return {self.name}

    def holds_for(self, *, failure: Failure) -> bool:
        return vars(failure).get(self.name) is self.value

    def simplify(self, *, allowed: dict[str, AllowedValues]) -> Condition:
        return self


@dataclass(kw_only=True)
class NamedConditionReader(ConditionReader):
    """
    Also reads ``maple(failure)`` of plain Python and ``case_variable.maple == True`` of
    the condition language.
    """

    def read(self, *, node: ast.expr) -> Condition:
        """
        As :meth:`ConditionReader.read`, with a name that is asked for as a condition.
        """
        name = self.find_named(node=node)
        if name is not None:
            return NamedCondition(name=name, value=True)
        return super().read(node=node)

    def read_comparison(
        self, *, left: ast.expr, operator: ast.cmpop, right: ast.expr
    ) -> Condition:
        """
        As :meth:`ConditionReader.read_comparison`, with a name on the left side.
        """
        name = self.find_named(node=left)
        if name is None:
            return super().read_comparison(left=left, operator=operator, right=right)
        value: Any = self.read_value(node=right)
        can_be_asked = value is True or (value is False and name == Topic.BEARS_HARDER)
        if not (isinstance(operator, (ast.Eq, ast.Is)) and can_be_asked):
            raise NotReadableError(text=f"{ast.unparse(left)} {ast.unparse(right)}")
        return NamedCondition(name=name, value=value)

    def find_named(self, *, node: ast.expr) -> str | None:
        """
        :param node: An expression.
        :return: The conclusion it asks for, ``None`` when it asks for none.
        """
        known = {*CodeWord, Topic.BEARS_HARDER}
        match node:
            case ast.Call(
                func=ast.Name(id=name), args=[ast.Name(id=self.failure_name)]
            ) if name in known:
                return name
            case ast.Attribute(value=ast.Name(id=self.failure_name), attr=name) if (
                name in known
            ):
                return name
        return None
