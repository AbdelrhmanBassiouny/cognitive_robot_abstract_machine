"""
A second, very simple way to decide what conditions and rules mean, written without EQL,
and a source of random conditions to compare both with.
"""

from __future__ import annotations

import operator
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from random import Random

from typing_extensions import Any

from .grasp_report import Ending, GraspReport, Remedy

# %% values


@dataclass(kw_only=True)
class Term(ABC):
    """
    Something that has a value for a case.
    """

    @abstractmethod
    def text(self) -> str:
        """
        :return: The term as a condition writes it.
        """

    @abstractmethod
    def value(self, *, case: GraspReport) -> Any:
        """
        :param case: A case.
        :return: The value for the case, ``None`` when an attribute it reads has none.
        """


@dataclass(kw_only=True)
class Constant(Term):
    """
    A value that is the same for every case.
    """

    content: Any
    """
    The value.
    """

    def text(self) -> str:
        if isinstance(self.content, Ending):
            return f"Ending.{self.content.name}"
        return repr(self.content)

    def value(self, *, case: GraspReport) -> Any:
        return self.content


@dataclass(kw_only=True)
class Reading(Term):
    """
    The value of an attribute.
    """

    attribute_name: str
    """
    The name of the attribute.
    """

    def text(self) -> str:
        return f"case_variable.{self.attribute_name}"

    def value(self, *, case: GraspReport) -> Any:
        return vars(case)[self.attribute_name]


@dataclass(kw_only=True)
class Calculation(Term):
    """
    A calculation with two numbers.
    """

    symbol: str
    """
    The sign of the calculation.
    """

    left: Term
    """
    The first number.
    """

    right: Term
    """
    The second number.
    """

    def text(self) -> str:
        return f"({self.left.text()} {self.symbol} {self.right.text()})"

    def value(self, *, case: GraspReport) -> Any:
        left, right = self.left.value(case=case), self.right.value(case=case)
        if left is None or right is None:
            return None
        if self.symbol == "+":
            return left + right
        if self.symbol == "-":
            return left - right
        return left * right


# %% conditions


@dataclass(kw_only=True)
class ReferenceCondition(ABC):
    """
    Something that is true or false for a case.
    """

    @abstractmethod
    def text(self) -> str:
        """
        :return: The condition in the condition language.
        """

    @abstractmethod
    def is_true(self, *, case: GraspReport) -> bool:
        """
        :param case: A case.
        :return: Whether the condition is true for the case.
        """


@dataclass(kw_only=True)
class Flag(ReferenceCondition):
    """
    A truth value that stands alone.
    """

    attribute_name: str
    """
    The name of the attribute that holds it.
    """

    def text(self) -> str:
        return f"case_variable.{self.attribute_name}"

    def is_true(self, *, case: GraspReport) -> bool:
        return vars(case)[self.attribute_name] is True


@dataclass(kw_only=True)
class IsMissing(ReferenceCondition):
    """
    The question whether an attribute has no value.
    """

    attribute_name: str
    """
    The name of the attribute.
    """

    is_expected: bool
    """
    Whether the condition is true when the value is missing, and not when it is there.
    """

    def text(self) -> str:
        symbol = "==" if self.is_expected else "!="
        return f"case_variable.{self.attribute_name} {symbol} None"

    def is_true(self, *, case: GraspReport) -> bool:
        return (vars(case)[self.attribute_name] is None) == self.is_expected


@dataclass(kw_only=True)
class Comparison(ReferenceCondition):
    """
    A comparison of two values, which is false when one of them is missing.
    """

    symbol: str
    """
    The sign of the comparison.
    """

    left: Term
    """
    The first value.
    """

    right: Term
    """
    The second value.
    """

    def text(self) -> str:
        return f"{self.left.text()} {self.symbol} {self.right.text()}"

    def is_true(self, *, case: GraspReport) -> bool:
        left, right = self.left.value(case=case), self.right.value(case=case)
        if left is None or right is None:
            return False
        compare = {
            "==": operator.eq,
            "!=": operator.ne,
            "<": operator.lt,
            "<=": operator.le,
            ">": operator.gt,
            ">=": operator.ge,
        }[self.symbol]
        return compare(left, right)


@dataclass(kw_only=True)
class Combination(ReferenceCondition):
    """
    Several conditions joined by one word.
    """

    word: str
    """
    The word: ``and_``, ``or_`` or ``not_``.
    """

    parts: list[ReferenceCondition]
    """
    The joined conditions.
    """

    def text(self) -> str:
        return f"{self.word}({', '.join(part.text() for part in self.parts)})"

    def is_true(self, *, case: GraspReport) -> bool:
        truths = [part.is_true(case=case) for part in self.parts]
        if self.word == "not_":
            return not truths[0]
        return all(truths) if self.word == "and_" else any(truths)


# %% rules


@dataclass(kw_only=True)
class ReferenceRule:
    """
    A rule with its exceptions, the oldest of which is asked first.
    """

    condition: ReferenceCondition
    """
    When it fires.
    """

    conclusion: Remedy
    """
    What it concludes.
    """

    exceptions: list[ReferenceRule] = field(default_factory=list)
    """
    The rules that correct it.
    """


@dataclass(kw_only=True)
class ReferenceRules:
    """
    Rules that are asked one after the other until one fires.
    """

    rules: list[ReferenceRule] = field(default_factory=list)
    """
    The rules that correct no other rule, the oldest first.
    """

    def find_firing_rule(self, *, case: GraspReport) -> ReferenceRule | None:
        """
        :param case: A case.
        :return: The rule whose conclusion counts for the case.
        """
        firing_rule = None
        candidates = self.rules
        while True:
            next_rule = next(
                (rule for rule in candidates if rule.condition.is_true(case=case)), None
            )
            if next_rule is None:
                return firing_rule
            firing_rule = next_rule
            candidates = next_rule.exceptions

    def conclude(self, *, case: GraspReport) -> Any:
        """
        :param case: A case.
        :return: The conclusion, or ``...`` when no rule fires.
        """
        rule = self.find_firing_rule(case=case)
        return ... if rule is None else rule.conclusion

    def add(self, *, case: GraspReport, rule: ReferenceRule) -> None:
        """
        :param case: The case the rule is written for.
        :param rule: The new rule, which corrects the rule that fires for the case.
        """
        firing_rule = self.find_firing_rule(case=case)
        siblings = self.rules if firing_rule is None else firing_rule.exceptions
        siblings.append(rule)


# %% random examples


@dataclass(kw_only=True)
class ExampleSource:
    """
    Draws random cases and conditions whose values often meet.
    """

    random: Random
    """
    Where the chance comes from.
    """

    def draw_case(self) -> GraspReport:
        """
        :return: A random case.
        """
        choose = self.random.choice
        return GraspReport(
            ending=choose(list(Ending)),
            opening=self.draw_number(),
            tries=self.random.randint(-2, 2),
            object_name=choose(["cup", "pan", ""]),
            was_dark=choose([True, False]),
            load=choose([None, self.draw_number()]),
            warned=choose([None, True, False]),
        )

    def draw_number(self) -> float:
        """
        :return: One of a few numbers, so that equal ones are common.
        """
        return self.random.choice([-1.5, -1.0, 0.0, 0.5, 1.0, 2.0, 2.5])

    def draw_condition(self, *, depth: int) -> ReferenceCondition:
        """
        :param depth: How many combinations may stand inside each other.
        :return: A random condition.
        """
        if depth == 0 or self.random.random() < 0.2:
            return self.draw_simple_condition()
        word = self.random.choice(["and_", "or_", "not_"])
        number_of_parts = 1 if word == "not_" else self.random.randint(2, 3)
        return Combination(
            word=word,
            parts=[
                self.draw_condition(depth=depth - 1) for _ in range(number_of_parts)
            ],
        )

    def draw_likely_condition(
        self, *, case: GraspReport, depth: int
    ) -> ReferenceCondition:
        """
        :param case: A case.
        :param depth: How many combinations may stand inside each other.
        :return: A random condition that is mostly true for the case.
        """
        condition = self.draw_condition(depth=depth)
        while not condition.is_true(case=case) and self.random.random() < 0.95:
            condition = self.draw_condition(depth=depth)
        return condition

    def draw_simple_condition(self) -> ReferenceCondition:
        """
        :return: A random condition without parts.
        """
        choose = self.random.choice
        equality = choose(["==", "!="])
        match self.random.randrange(6):
            case 0:
                return Flag(attribute_name=choose(["was_dark", "warned"]))
            case 1:
                return IsMissing(
                    attribute_name=choose(["load", "warned"]),
                    is_expected=choose([True, False]),
                )
            case 2:
                return Comparison(
                    symbol=equality,
                    left=Reading(attribute_name="ending"),
                    right=Constant(content=choose(list(Ending))),
                )
            case 3:
                return Comparison(
                    symbol=equality,
                    left=Constant(content=choose(["cup", "pan"])),
                    right=Reading(attribute_name="object_name"),
                )
            case 4:
                return Comparison(
                    symbol=equality,
                    left=Reading(attribute_name=choose(["was_dark", "warned"])),
                    right=Constant(content=choose([True, False])),
                )
            case _:
                sides = [
                    self.draw_number_term(depth=2),
                    choose(
                        [
                            Constant(content=self.draw_number()),
                            self.draw_number_term(depth=1),
                        ]
                    ),
                ]
                self.random.shuffle(sides)
                return Comparison(
                    symbol=choose(["==", "!=", "<", "<=", ">", ">="]),
                    left=sides[0],
                    right=sides[1],
                )

    def draw_number_term(self, *, depth: int) -> Term:
        """
        :param depth: How many calculations may stand inside each other.
        :return: A random number that depends on the case.
        """
        choose = self.random.choice
        reading = Reading(attribute_name=choose(["opening", "tries", "load"]))
        if depth == 0 or self.random.random() < 0.6:
            return reading
        operands = [
            reading,
            choose(
                [
                    Constant(content=self.draw_number()),
                    self.draw_number_term(depth=depth - 1),
                ]
            ),
        ]
        self.random.shuffle(operands)
        return Calculation(
            symbol=choose(["+", "-", "*"]), left=operands[0], right=operands[1]
        )
