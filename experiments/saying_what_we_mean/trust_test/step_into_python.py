"""
Steps into a running Python goal: its code is rewritten so that every requirement and
every fact is worked out only when asked for, and can be replaced or refused then.
"""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field

from checks import allowed_builtins
from conditions import Fact, Relation
from krrood.exceptions import DataclassException
from krrood.patterns.called_positionally import called_positionally
from laws import KitchenLaws
from read_python import compile_for_stand_ins
from relations import name_of
from situation import Situation
from typing_extensions import Callable
from written_goals import Kitchen, Language, known_names

# %% ending a run


@dataclass(kw_only=True)
class RunWasStopped(DataclassException):
    """
    A goal was stopped before one of its requirements.
    """

    def error_message(self) -> str:
        return "The goal was stopped on purpose."

    def suggest_correction(self) -> str:
        return "Go on with what is known so far."


# %% the run


@dataclass(kw_only=True)
class SteppedRun:
    """
    One run of a Python goal whose last line is an ``and`` of its requirements.
    """

    code: str
    """
    The code, in which the goal is called ``goal``.
    """

    kitchen: Situation
    """
    The kitchen it is asked about.
    """

    laws: KitchenLaws
    """
    Know the one spelling of a fact.
    """

    pretended: dict[Fact, float | bool] = field(default_factory=dict)
    """
    Facts that are taken to be something else.
    """

    turned: int | None = None
    """
    The position of a requirement whose opposite is to take its place once the first one
    has been worked out.
    """

    stop_before: int | None = None
    """
    The position of a requirement that is not to be worked out.
    """

    asked: list[Fact] = field(default_factory=list)
    """
    What was asked, in order.
    """

    is_inside_goal: bool = False
    """
    Whether the goal's own ``and`` was reached.
    """

    def verdict(self) -> bool:
        """
        :return: What the goal says.
        """
        space = known_names(language=Language.PYTHON)
        for relation in Relation:
            space[relation.value] = self._watched_(
                relation=relation, function=space[relation.value]
            )
        space |= {
            "__builtins__": allowed_builtins(),
            "math": math,
            "_every_": self.every,
            "_some_": lambda *parts: any(part() for part in parts),
            "_opposite_": lambda value: not value,
        }
        exec(compile_for_stand_ins(code=self.code), space)
        return bool(
            space["goal"](Kitchen(situation=self.kitchen, language=Language.PYTHON))
        )

    @called_positionally
    def every(self, *parts: Callable[[], object]) -> bool:
        """
        :param parts: The operands of an ``and``, each to be worked out when needed.
        :return: Whether all hold. The first ``and`` that is met is the goal's own.
        """
        if self.is_inside_goal:
            return all(part() for part in parts)
        self.is_inside_goal = True
        requirements = list(parts)
        for position in range(len(requirements)):
            if position == self.stop_before:
                raise RunWasStopped()
            holds = bool(requirements[position]())
            if position == self.turned:
                holds = not holds
            if not holds:
                return False
        return True

    def _watched_(
        self, *, relation: Relation, function: Callable[..., object]
    ) -> Callable[..., object]:
        """
        :param relation: A relation.
        :param function: What works it out.
        :return: The same, noting what is asked and heeding what is pretended.
        """

        def ask(**given: object) -> object:
            match relation:
                case Relation.OPENING:
                    subject, other = given["place"], given.get("door", "")
                case Relation.IS_INSIDE:
                    subject, other = given["thing"], given["place"]
                case _:
                    subject, other = given["thing"], given.get("other", "")
            fact = self.laws.same_fact(
                fact=Fact(
                    relation=relation, subject=name_of(subject), other=name_of(other)
                )
            )
            if relation is not Relation.RADIUS:
                self.asked.append(fact)
            return self.pretended.get(fact, function(**given))

        return ask


def requirements_in(*, code: str) -> list[str] | None:
    """
    :param code: The code of a goal called ``goal``.
    :return: Its requirements as code, None if it is not a plain ``and`` in its last line.
    """
    goal = next(
        statement
        for statement in ast.parse(code).body
        if isinstance(statement, ast.FunctionDef) and statement.name == "goal"
    )
    last = goal.body[-1]
    has_other_ands = any(
        isinstance(node, ast.BoolOp | ast.Compare)
        for statement in goal.body[:-1]
        for node in ast.walk(statement)
    )
    if (
        has_other_ands
        or not isinstance(last, ast.Return)
        or not isinstance(last.value, ast.BoolOp)
        or not isinstance(last.value.op, ast.And)
    ):
        return None
    return [ast.unparse(value) for value in last.value.values]
