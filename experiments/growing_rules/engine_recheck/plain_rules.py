"""
Reads rules in plain Python, without the rule engine.

A rule counts when its condition holds and no earlier rule counted; the first of its
exceptions that counts wins over it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from enum import Enum, StrEnum
from pathlib import Path

from typing_extensions import Any, Self

from recount import PlainReader

# %% conditions


class CaseName(StrEnum):
    """
    The names a condition and a saved file use.
    """

    CASE = "case_variable"
    """
    The case in a condition.
    """

    QUERY = "query"
    """
    The rules in a saved file.
    """

    CORNER_CASES = "RDR_CORNER_CASES"
    """
    The cases the rules in a saved file were written for.
    """


@dataclass(kw_only=True)
class CaseReader(PlainReader):
    """
    Reads a condition about any kind of case.
    """

    @classmethod
    def from_case(cls, *, case: Any) -> Self:
        """
        :param case: A case.
        :return: What reads conditions for it.
        """
        return cls(
            values={
                name: value.name if isinstance(value, Enum) else value
                for name, value in vars(case).items()
            }
        )

    def find_value(self, *, node: ast.expr) -> Any:
        """
        Overrides :meth:`PlainReader.find_value`: the members of every enumeration are
        read as their names.
        """
        match node:
            case ast.Attribute(value=ast.Name(id=owner), attr=name) if (
                owner != CaseName.CASE
            ):
                return name
        return super().find_value(node=node)

    def holds(self, *, node: ast.expr) -> bool:
        """
        Overrides :meth:`PlainReader.holds`: an attribute may stand alone, and holds when
        it is true.
        """
        if isinstance(node, ast.Attribute):
            return self.find_value(node=node) is True
        return super().holds(node=node)


# %% rules


@dataclass(kw_only=True)
class PlainRule:
    """
    A rule with its exceptions.
    """

    condition: ast.expr
    """
    When it applies.
    """

    conclusion: Any
    """
    What it concludes, a member of an enumeration by its name.
    """

    exceptions: list[PlainRule] = field(default_factory=list)
    """
    What wins over it, the first that counts.
    """

    @classmethod
    def from_text(
        cls,
        *,
        condition: str,
        conclusion: Any,
        exceptions: list[PlainRule] | None = None,
    ) -> Self:
        """
        :param condition: When it applies.
        :param conclusion: What it concludes.
        :param exceptions: Its exceptions, ``None`` for none.
        :return: The rule.
        """
        return cls(
            condition=ast.parse(condition.strip(), mode="eval").body,
            conclusion=conclusion.name if isinstance(conclusion, Enum) else conclusion,
            exceptions=exceptions or [],
        )

    def find_counting(self, *, reader: CaseReader) -> PlainRule | None:
        """
        :param reader: Reads conditions for a case.
        :return: The rule that decides about the case, ``None`` when this one does not
            apply.
        """
        if not reader.holds(node=self.condition):
            return None
        found = (one.find_counting(reader=reader) for one in self.exceptions)
        return next((one for one in found if one is not None), self)


@dataclass(kw_only=True)
class PlainRules:
    """
    Rules in order.
    """

    rules: list[PlainRule]
    """
    The rules.
    """

    def find_counting(self, *, case: Any) -> PlainRule | None:
        """
        :param case: A case.
        :return: The rule that decides about it, ``None`` when no rule applies.
        """
        reader = CaseReader.from_case(case=case)
        found = (one.find_counting(reader=reader) for one in self.rules)
        return next((one for one in found if one is not None), None)


# %% saved files


@dataclass(kw_only=True)
class SavedRulesFile:
    """
    A file with saved rules, read without running it.
    """

    path: Path
    """
    The file.
    """

    tree: ast.Module = field(init=False)
    """
    Its content.
    """

    rules: PlainRules = field(init=False)
    """
    The rules.
    """

    in_file_order: list[PlainRule] = field(init=False, default_factory=list)
    """
    Every rule in the order of the file, which can name the alternatives of a rule before
    its exceptions.
    """

    def __post_init__(self) -> None:
        """
        Read the file once.
        """
        self.tree = ast.parse(self.path.read_text())
        self.rules = self.read_rules()

    def read_rules(self) -> PlainRules:
        """
        :return: The rules.
        """
        [block] = [node for node in self.tree.body if isinstance(node, ast.With)]
        [condition] = [
            node.value.args[0]
            for node in self.tree.body
            if isinstance(node, ast.Assign)
            and node.targets[0].id == CaseName.QUERY
            and isinstance(node.value, ast.Call)
        ]
        return PlainRules(rules=self.read_block(condition=condition, block=block))

    def read_block(self, *, condition: ast.expr, block: ast.With) -> list[PlainRule]:
        """
        :param condition: When the first rule of the block applies.
        :param block: The conclusion of a rule with everything under it.
        :return: The rule, and its alternatives after it.
        """
        [conclusion] = [
            node.value.args[1].attr
            for node in block.body
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
        ]
        rule = PlainRule(
            condition=self.name_case(condition=condition), conclusion=conclusion
        )
        self.in_file_order.append(rule)
        alternatives = []
        found = {"refinement": rule.exceptions, "alternative": alternatives}
        for node in block.body:
            if isinstance(node, ast.With):
                [call] = [one.context_expr for one in node.items]
                [inner] = call.args
                found[call.func.id] += self.read_block(condition=inner, block=node)
        return [rule, *alternatives]

    @staticmethod
    def name_case(*, condition: ast.expr) -> ast.expr:
        """
        :param condition: A condition as the file writes it.
        :return: The same, with the name for the case that conditions use.
        """
        for node in ast.walk(condition):
            # Names of enumerations begin with a capital letter, the case does not.
            if isinstance(node, ast.Attribute) and node.value.id[0].islower():
                node.value.id = CaseName.CASE.value
        return condition

    def read_corner_cases(self) -> list[dict[str, Any]]:
        """
        :return: The values of the case each rule was written for, in the order of the
            file.
        """
        [stored] = [
            node.value
            for node in self.tree.body
            if isinstance(node, ast.Assign)
            and node.targets[0].id == CaseName.CORNER_CASES
        ]
        reader = CaseReader(values={})
        return [
            {one.arg: reader.find_value(node=one.value) for one in call.keywords}
            for call in stored.values
        ]
