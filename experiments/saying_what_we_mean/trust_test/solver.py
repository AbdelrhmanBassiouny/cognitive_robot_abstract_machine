"""
Asks a solver, a separate program, whether conditions can hold together in any possible
kitchen. It is handed text in the format all such solvers share.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field

from conditions import (
    AmountCompares,
    Comparison,
    Condition,
    Every,
    Fact,
    FactHolds,
    Known,
    Opposite,
    Some,
)
from laws import KitchenLaws

# %% what comes back


@dataclass(kw_only=True)
class Verdict:
    """
    What the solver says of some conditions taken together.
    """

    is_possible: bool | None
    """
    Whether a possible kitchen fulfils them all, None if the solver gave up.
    """

    example: dict[Fact, float | bool] = field(default_factory=dict)
    """
    The facts of such a kitchen, if there is one.
    """

    clashing: list[int] = field(default_factory=list)
    """
    If there is none, the positions of conditions that cannot hold together, as few as
    the solver could find.
    """


# %% asking


@dataclass(kw_only=True)
class Solver:
    """
    Puts conditions about one kitchen to the solver.
    """

    laws: KitchenLaws
    """
    What is true of every kitchen.
    """

    command: tuple[str, ...]
    """
    The program to run. It reads the question from its input.
    """

    seconds: int = 20
    """
    How long one question may take.
    """

    margin: float = 0.00001
    """
    How clear of every limit an example should be, so that rounding does not decide.
    """

    def ask(self, *, conditions: list[Condition]) -> Verdict:
        """
        :param conditions: Conditions about the kitchen.
        :return: Whether they can all hold at once. The example is clear of every limit
            if there is such a one.
        """
        clear = self._ask_once_(conditions=conditions, margin=self.margin)
        if clear.is_possible:
            return clear
        return self._ask_once_(conditions=conditions, margin=0.0)

    def _ask_once_(self, *, conditions: list[Condition], margin: float) -> Verdict:
        """
        :param conditions: Conditions about the kitchen.
        :param margin: How clear of every limit the kitchen must be.
        :return: Whether they can all hold at once.
        """
        writer = QuestionWriter(laws=self.laws, margin=margin)
        parts = [writer.text_of(condition=condition) for condition in conditions]
        lines = [
            "(set-option :produce-unsat-cores true)",
            "(set-option :smt.core.minimize true)",
            *writer.lines_about_facts(),
            *(
                f"(assert (! {part} :named c{index}))"
                for index, part in enumerate(parts)
            ),
            "(check-sat)",
            f"(get-value ({' '.join(['true', *writer.names.values()])}))",
            "(get-unsat-core)",
        ]
        done = subprocess.run(
            [*self.command, "-in", f"-T:{self.seconds}"],
            input="\n".join(lines),
            capture_output=True,
            text=True,
        )
        first, _, rest = done.stdout.partition("\n")
        if first == "unsat":
            clashing = [int(index) for index in re.findall(r"\bc(\d+)\b", rest)]
            return Verdict(is_possible=False, clashing=sorted(clashing))
        if first != "sat":
            return Verdict(is_possible=None)
        return Verdict(is_possible=True, example=writer.values_in(text=rest))


@dataclass(kw_only=True)
class QuestionWriter:
    """
    Writes conditions as the solver reads them.
    """

    laws: KitchenLaws
    """
    The laws, which also know the one spelling of each fact.
    """

    margin: float = 0.0
    """
    How clear of every limit the kitchen must be.
    """

    names: dict[Fact, str] = field(default_factory=dict)
    """
    What each fact is called in the question.
    """

    def name_of(self, *, fact: Fact) -> str:
        """
        :param fact: A fact.
        :return: What it is called in the question.
        """
        same = self.laws.same_fact(fact=fact)
        return self.names.setdefault(same, f"f{len(self.names)}")

    def lines_about_facts(self) -> list[str]:
        """
        :return: A declaration of each fact, and the laws that bind them.
        """
        asked = set()
        laws: list[Condition] = []
        while asked != set(self.names):
            asked = set(self.names)
            laws = self.laws.about(facts=asked)
            for law in laws:
                for fact in law.facts():
                    self.name_of(fact=fact)
        kinds = {True: "Bool", False: "Real"}
        return [
            *(
                f"(declare-const {name} {kinds[fact.relation.is_true_or_false]})"
                for fact, name in self.names.items()
            ),
            *(f"(assert {self.text_of(condition=law)})" for law in laws),
        ]

    def text_of(self, *, condition: Condition, wanted: bool = True) -> str:
        """
        :param condition: A condition.
        :param wanted: Whether it is to hold or to fail.
        :return: That, as the solver reads it.
        """
        match condition:
            case Known():
                return "true" if condition.truth is wanted else "false"
            case FactHolds():
                name = self.name_of(fact=condition.fact)
                return name if wanted else f"(not {name})"
            case Opposite():
                return self.text_of(condition=condition.condition, wanted=not wanted)
            case Every() | Some():
                word = "and" if isinstance(condition, Every) is wanted else "or"
                parts = [
                    self.text_of(condition=part, wanted=wanted)
                    for part in condition.parts
                ]
                return (
                    f"({word} {'true' if word == 'and' else 'false'} {' '.join(parts)})"
                )
            case AmountCompares():
                return self._comparison_text_(condition=condition, wanted=wanted)

    def _comparison_text_(self, *, condition: AmountCompares, wanted: bool) -> str:
        """
        :param condition: A comparison of an amount with zero.
        :param wanted: Whether it is to hold or to fail.
        :return: That, as the solver reads it.
        """
        shares = [
            f"(* {_number(value=share)} {self.name_of(fact=fact)})"
            for fact, share in condition.amount.shares
        ]
        constant = _number(value=condition.amount.constant)
        total = f"(+ {constant} {' '.join(shares)} 0.0)"
        comparison = condition.comparison
        if comparison is Comparison.EQUAL:
            return f"(= {total} 0.0)" if wanted else f"(not (= {total} 0.0))"
        if not self.margin or not condition.amount.constant:
            text = f"({comparison} {total} 0.0)"
            return text if wanted else f"(not {text})"
        is_low = comparison in (Comparison.BELOW, Comparison.AT_MOST)
        if is_low is wanted:
            return f"(< {total} {_number(value=-self.margin)})"
        return f"(> {total} {_number(value=self.margin)})"

    def values_in(self, *, text: str) -> dict[Fact, float | bool]:
        """
        :param text: The values the solver found.
        :return: The value of each fact.
        """
        nested = r"\((?:[^()]|\([^()]*\))*\)"
        given = dict(re.findall(rf"\((f\d+) ([\w.]+|{nested})\)", text))
        return {fact: _value(text=given[name]) for fact, name in self.names.items()}


# %% numbers as text


def _number(*, value: float) -> str:
    """
    :param value: A number.
    :return: It as the solver reads it.
    """
    text = f"{abs(value):.15f}"
    return f"(- {text})" if value < 0 else text


def _value(*, text: str) -> float | bool:
    """
    :param text: A value as the solver writes it, such as ``(/ 3.0 5.0)``.
    :return: The value.
    """
    if text in ("true", "false"):
        return text == "true"
    numbers = [float(part) for part in re.findall(r"[\d.]+", text)]
    size = numbers[0] / numbers[1] if "/" in text else numbers[0]
    return -size if "(-" in text else size
