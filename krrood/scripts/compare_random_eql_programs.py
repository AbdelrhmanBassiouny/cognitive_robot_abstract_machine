"""
Compare random entity query language programs with what the same text means when it is
read as loops over lists.

Usage: ``python compare_random_eql_programs.py [number of programs of each kind]``.

Each kind of program is a subclass of :class:`RandomProgram` and is reported on its own,
with the shortest program that gave a wrong answer. A kind whose programs must be refused
has to raise an error for them, which is counted apart from the wrong answers.
"""

from __future__ import annotations

import operator
import sys
from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass, field, replace
from enum import StrEnum
from itertools import islice, product
from random import Random
from types import TracebackType

from typing_extensions import Any, Callable, Iterator, NamedTuple, Self

from krrood.entity_query_language.factories import (
    add,
    alternative,
    an,
    deduced_variable,
    entity,
    in_,
    inference,
    next_rule,
    refinement,
    set_of,
    variable,
    variable_from,
)
from krrood.entity_query_language.query.query import Query
from krrood.patterns.classproperty import classproperty
from krrood.utils import recursive_subclasses

# %% rule trees and their meaning


class Answers(Counter[tuple[Any, ...]]):
    """
    The rows a program gives and how often each is given.
    """


@dataclass(frozen=True, kw_only=True)
class LabelledNumber:
    """
    What a rule concludes about a number.
    """

    number: int
    """
    The number the rule held for.
    """
    label: str
    """
    The label of the rule.
    """


@dataclass(kw_only=True)
class Rule:
    """
    A rule with its exceptions and its alternatives, and what it means without a query.
    """

    label: str
    """
    What the rule concludes.
    """
    numbers: list[int]
    """
    The numbers the condition of the rule holds for.
    """
    refinements: list[Rule] = field(default_factory=list)
    """
    The exceptions, of which the first that concludes wins over this rule.
    """
    alternatives: list[Rule] = field(default_factory=list)
    """
    The rules tried in turn for a number this rule does not hold for.
    """

    @classmethod
    def from_random(
        cls, *, random: Random, numbers: list[int], label: str, depth: int
    ) -> Self:
        """
        :param random: The source of every choice.
        :param numbers: The numbers a condition can hold for.
        :param label: The label of the rule, which those below it extend.
        :param depth: How many more levels of refinements the rule may have.
        :return: A random rule tree.
        """
        rule = cls(
            label=label, numbers=random.sample(numbers, random.randint(0, len(numbers)))
        )
        if depth == 0:
            return rule
        for branches, kind in (
            (rule.refinements, "refinement"),
            (rule.alternatives, "alternative"),
        ):
            for index in range(random.randint(0, 2)):
                branch = cls.from_random(
                    random=random,
                    numbers=numbers,
                    label=f"{label}.{kind}{index}",
                    depth=depth - 1,
                )
                branch.alternatives = (
                    [] if branches is rule.alternatives else branch.alternatives
                )
                branches.append(branch)
        return rule

    def concluded_label(self, *, number: int) -> str | None:
        """
        :param number: The number to conclude about.
        :return: The label the rule tree gives the number, if any.
        """
        if number not in self.numbers:
            branches, own_label = self.alternatives, None
        else:
            branches, own_label = self.refinements, self.label
        labels = (branch.concluded_label(number=number) for branch in branches)
        return next((label for label in labels if label is not None), own_label)

    def __str__(self) -> str:
        """
        :return: The rule tree in one line.
        """
        branches = " ".join(
            str(rule) for rule in (*self.refinements, *self.alternatives)
        )
        return f"{self.label}{sorted(self.numbers)}" + (
            f" ({branches})" if branches else ""
        )


# %% random programs


@dataclass(kw_only=True)
class RandomProgram(ABC):
    """
    A program chosen at random, whose answers are known from loops over lists.
    """

    random: Random
    """
    The source of every choice.
    """

    @classproperty
    def numbers(cls) -> list[int]:
        """
        :return: Every number a program is about.
        """
        return [1, 2, 3, 4]

    @abstractmethod
    def expected_answers(self) -> Answers:
        """
        :return: The answers the text of the program means.
        """

    @abstractmethod
    def actual_answers(self) -> Answers:
        """
        :return: The answers the entity query language gives.
        """

    @abstractmethod
    def __str__(self) -> str:
        """
        :return: The program in one line.
        """


@dataclass(kw_only=True)
class RuleTree(RandomProgram):
    """
    A rule tree over some numbers, written in one block and read once.
    """

    first_rule: Rule = field(init=False)
    """
    The rule whose condition is the ``where`` of the query.
    """
    next_rules: list[Rule] = field(init=False)
    """
    The rules that conclude in addition, each with alternatives of its own.
    """
    number: Any = field(init=False)
    """
    The variable the rules are about.
    """
    label: Any = field(init=False)
    """
    The variable the rules conclude.
    """
    selects_number: bool = field(init=False)
    """
    Whether the query selects the number next to its label, rather than one object that
    holds both.
    """

    def __post_init__(self) -> None:
        self.first_rule = Rule.from_random(
            random=self.random, numbers=self.numbers, label="first", depth=2
        )
        self.next_rules = [
            Rule.from_random(
                random=self.random, numbers=self.numbers, label=f"next{i}", depth=1
            )
            for i in range(self.random.choice([0, 0, 1, 2, 3]))
        ]
        self.selects_number = self.random.random() < 0.5
        self.number = self.create_number()
        self.label = deduced_variable(str if self.selects_number else LabelledNumber)

    def create_number(self) -> Any:
        """
        :return: The variable the rules are about.
        """
        return variable(int, domain=self.available_numbers())

    def available_numbers(self) -> list[int]:
        """
        :return: The numbers the variable takes.
        """
        return self.numbers

    def expected_answers(self) -> Answers:
        labels = (
            (number, rule.concluded_label(number=number))
            for number in self.available_numbers()
            for rule in (self.first_rule, *self.next_rules)
        )
        return Answers(answer for answer in labels if answer[1] is not None)

    def actual_answers(self) -> Answers:
        query = self.create_query()
        self.state_condition(query=query)
        self.write_rules(query=query)
        return self.read_answers(query=query)

    def create_query(self) -> Query:
        """
        :return: The query that holds the rules, still without a condition.
        """
        if self.selects_number:
            return set_of(self.number, self.label)
        return entity(self.label)

    def state_condition(self, *, query: Query) -> None:
        """
        State the condition of the first rule.

        :param query: The query that holds the rules.
        """
        query.where(in_(self.number, self.first_rule.numbers))

    def write_rules(self, *, query: Query) -> None:
        """
        Write every rule.

        :param query: The query that holds the rules.
        """
        with query:
            self.write_rule(query=query, rule=self.first_rule)
            self.write_next_rules(query=query)

    def write_next_rules(self, *, query: Query) -> None:
        """
        Write the rules that conclude in addition, in the block that is open. The first
        alternatives of each are written in its own block and the others after it, which
        means the same.

        :param query: The query that holds the rules.
        """
        for rule in self.next_rules:
            position = self.random.randint(0, len(rule.alternatives))
            in_own_block = replace(rule, alternatives=rule.alternatives[:position])
            self.write_branch(query=query, rule=in_own_block, kind=next_rule)
            for branch in rule.alternatives[position:]:
                self.write_branch(query=query, rule=branch, kind=alternative)

    def write_rule(self, *, query: Query, rule: Rule) -> None:
        """
        Write a conclusion and the branches of its rule in the block that is open.

        :param query: The query that holds the rules.
        :param rule: The rule to write.
        """
        self.write_conclusion(rule=rule)
        self.finish_statement(query=query)
        self.write_branches(query=query, rule=rule)

    def write_conclusion(self, *, rule: Rule) -> None:
        """
        Write what a rule concludes in the block that is open.

        :param rule: The rule that concludes.
        """
        concluded = (
            rule.label
            if self.selects_number
            else inference(LabelledNumber)(number=self.number, label=rule.label)
        )
        add(self.label, concluded)

    def write_branches(self, *, query: Query, rule: Rule) -> None:
        """
        Write the refinements and the alternatives of a rule in the block that is open.

        :param query: The query that holds the rules.
        :param rule: The rule whose branches are written.
        """
        for branch in rule.refinements:
            self.write_branch(query=query, rule=branch, kind=refinement)
        for branch in rule.alternatives:
            self.write_branch(query=query, rule=branch, kind=alternative)

    def write_branch(
        self, *, query: Query, rule: Rule, kind: Callable[..., Any]
    ) -> None:
        """
        Write a rule in a block of its own.

        :param query: The query that holds the rules.
        :param rule: The rule to write.
        :param kind: What opens the block.
        """
        with kind(in_(self.number, rule.numbers)):
            self.write_rule(query=query, rule=rule)

    def finish_statement(self, *, query: Query) -> None:
        """
        Do what this kind of program does between two statements, which is nothing here.

        :param query: The query that holds the rules.
        """

    def read_answers(self, *, query: Query) -> Answers:
        """
        :param query: The query that holds the rules.
        :return: Its answers.
        """
        return self.count_rows(rows=query.tolist())

    def count_rows(self, *, rows: list[Any]) -> Answers:
        """
        :param rows: What an evaluation of the query gave.
        :return: How often each number was given each label.
        """
        if self.selects_number:
            return Answers((row[self.number], row[self.label]) for row in rows)
        return Answers((row.number, row.label) for row in rows)

    def __str__(self) -> str:
        """
        :return: The rules, and what the query selects.
        """
        rules = " | ".join(str(rule) for rule in (self.first_rule, *self.next_rules))
        return f"{'set_of' if self.selects_number else 'entity'} {rules}"


@dataclass(kw_only=True)
class RuleTreeWithoutCondition(RuleTree):
    """
    A rule tree whose query states no condition, so that the first rule always holds.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.first_rule.numbers = self.numbers

    def state_condition(self, *, query: Query) -> None:
        pass


@dataclass(kw_only=True)
class RuleTreeUnderSwitch(RuleTree):
    """
    A rule tree whose query states a condition that does not mention the number.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.first_rule.numbers = self.numbers

    def state_condition(self, *, query: Query) -> None:
        switch = variable(int, domain=[1])
        query.where(switch > 0)


@dataclass(kw_only=True)
class RuleTreeOverQuery(RuleTree):
    """
    A rule tree over the numbers that a query with a condition of its own gives.
    """

    def available_numbers(self) -> list[int]:
        return [number for number in self.numbers if number > 1]

    def create_number(self) -> Any:
        number = variable(int, domain=self.numbers)
        return variable(int, domain=an(entity(number).where(number > 1)))


@dataclass(kw_only=True)
class QueryOverRuleTree(RuleTree):
    """
    A query with a condition over the objects that a rule tree concludes.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.selects_number = False
        self.label = deduced_variable(LabelledNumber)

    def expected_answers(self) -> Answers:
        return Answers(
            {
                answer: count
                for answer, count in super().expected_answers().items()
                if answer[0] > 1
            }
        )

    def read_answers(self, *, query: Query) -> Answers:
        concluded = variable(LabelledNumber, domain=query)
        return self.count_rows(
            rows=an(entity(concluded).where(concluded.number > 1)).tolist()
        )


# %% rule trees read in other ways


@dataclass(kw_only=True)
class RuleTreeAfterStoppedReading(RuleTree):
    """
    A rule tree that was read partly before it is read in full.
    """

    def read_answers(self, *, query: Query) -> Answers:
        list(islice(query.evaluate(), self.random.randint(1, 3)))
        return super().read_answers(query=query)


@dataclass(kw_only=True)
class RuleTreeReadInTurn(RuleTree):
    """
    A rule tree that two evaluations read in random turns, where a wrong answer of
    either counts.
    """

    def read_answers(self, *, query: Query) -> Answers:
        evaluations = [query.evaluate(), query.evaluate()]
        rows = [[], []]
        for _ in range(4 * len(self.numbers)):
            turn = self.random.randint(0, 1)
            rows[turn].extend(islice(evaluations[turn], 1))
        for turn, evaluation in enumerate(evaluations):
            rows[turn].extend(evaluation)
        first, second = (self.count_rows(rows=read) for read in rows)
        return first if first != self.expected_answers() else second


# %% rule trees written step by step


@dataclass(kw_only=True)
class RuleTreeWithLateFirstConclusion(RuleTree):
    """
    A rule tree whose first rule gets its conclusion in a second block.
    """

    def write_rules(self, *, query: Query) -> None:
        with query:
            self.write_branches(query=query, rule=self.first_rule)
            self.write_next_rules(query=query)
        with query:
            self.write_conclusion(rule=self.first_rule)


@dataclass(kw_only=True)
class RuleTreeReadWhileWritten(RuleTree):
    """
    A rule tree that is read between its rules.
    """

    def finish_statement(self, *, query: Query) -> None:
        if self.random.random() < 0.5:
            query.tolist()


class QueryChange(StrEnum):
    """
    A change of a query that leaves the answers of the programs here alone.
    """

    LIMIT = "limit"
    """
    A limit higher than the number of answers.
    """
    DISTINCT = "distinct"
    """
    Each answer once, as all are different.
    """
    QUANTIFY = "quantify"
    """
    A quantifier that takes every answer.
    """


@dataclass(kw_only=True)
class RuleTreeOfChangedQuery(RuleTree):
    """
    A rule tree whose query is changed between its rules, in ways that leave its answers
    alone.
    """

    changes: list[QueryChange] = field(default_factory=list, init=False)
    """
    The changes made so far.
    """

    def finish_statement(self, *, query: Query) -> None:
        change = self.random.choice([*QueryChange, None])
        if change is None:
            return
        self.changes.append(change)
        match change:
            case QueryChange.LIMIT:
                query.limit(n=1000)
            case QueryChange.DISTINCT:
                query.distinct()
            case QueryChange.QUANTIFY:
                an(query)

    def __str__(self) -> str:
        """
        :return: The rules and the changes.
        """
        return f"{super().__str__()} changed by {', '.join(self.changes)}"


@dataclass(kw_only=True)
class RuleTreeWithLateConditions(RuleTree):
    """
    A rule tree whose query gets its conditions at any time, before, between or after
    the rules, which means the same as stating all of them before the rules.
    """

    conditions: list[list[int]] = field(init=False)
    """
    The numbers each condition holds for, in the order the conditions are stated.
    """
    stated: list[str] = field(default_factory=list, init=False)
    """
    What was done so far that is not a rule.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.conditions = [
            self.random.sample(self.numbers, 4)
            for _ in range(self.random.choice([1, 2, 3]))
        ]
        self.conditions.append(self.first_rule.numbers)
        self.random.shuffle(self.conditions)
        self.first_rule.numbers = [
            number
            for number in self.numbers
            if all(number in condition for condition in self.conditions)
        ]

    def state_condition(self, *, query: Query) -> None:
        self.finish_statement(query=query)

    def write_rules(self, *, query: Query) -> None:
        super().write_rules(query=query)
        while self.conditions:
            self.state_next_condition(query=query)

    def state_next_condition(self, *, query: Query) -> None:
        """
        :param query: The query to give its next condition.
        """
        numbers = self.conditions.pop(0)
        self.stated.append(f"where {numbers}")
        query.where(in_(self.number, numbers))

    def finish_statement(self, *, query: Query) -> None:
        if self.conditions and self.random.random() < 0.3:
            self.state_next_condition(query=query)
        if self.random.random() < 0.2:
            self.stated.append("read")
            query.tolist()

    def __str__(self) -> str:
        """
        :return: The rules, and what was stated between them.
        """
        return f"{super().__str__()} stated {', '.join(self.stated)}"


class Reading(NamedTuple):
    """
    An evaluation that was started and stopped after some answers.
    """

    complete: list[Any]
    """
    The rows an evaluation read at once when this one was started.
    """
    rows: list[Any]
    """
    The rows read so far.
    """
    remaining: Iterator[Any]
    """
    The rows still to read.
    """


@dataclass(kw_only=True)
class RuleTreeChangedWhileRead(RuleTreeWithLateConditions):
    """
    A rule tree of which several evaluations are under way while its rules and
    conditions are still being written. Each has to end with the answers the program had
    when it was started.
    """

    readings: list[Reading] = field(default_factory=list, init=False)
    """
    The evaluations started so far.
    """
    reads_through_variable: bool = field(init=False)
    """
    Whether the readings are of a query around the one that holds the rules.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.reads_through_variable = (
            not self.selects_number and self.random.random() < 0.5
        )

    def finish_statement(self, *, query: Query) -> None:
        if self.conditions and self.random.random() < 0.3:
            self.state_next_condition(query=query)
        for reading in self.readings:
            reading.rows.extend(islice(reading.remaining, self.random.choice([0, 1])))
        if self.random.random() < 0.5:
            self.start_reading(query=query)

    def start_reading(self, *, query: Query) -> None:
        """
        Start an evaluation and read its first answers.

        :param query: The query that holds the rules.
        """
        read_query = query
        if self.reads_through_variable:
            earlier = variable(int, domain=[1, 2])
            read_query = set_of(earlier, variable_from(query))
        remaining = iter(read_query.evaluate())
        number = self.random.choice([0, 1, 2])
        self.stated.append(f"start reading {number}")
        reading = Reading(
            complete=read_query.tolist(),
            rows=list(islice(remaining, number)),
            remaining=remaining,
        )
        self.readings.append(reading)

    def expected_answers(self) -> Answers:
        return Answers()

    def read_answers(self, *, query: Query) -> Answers:
        self.start_reading(query=query)
        answers = Answers()
        for index, reading in enumerate(self.readings):
            reading.rows.extend(reading.remaining)
            complete, read = (
                Counter(
                    str(row if isinstance(row, LabelledNumber) else tuple(row.values()))
                    for row in rows
                )
                for rows in (reading.complete, reading.rows)
            )
            for row, count_ in ((read - complete) + (complete - read)).items():
                answers[(index, row)] = count_
        return answers


@dataclass(kw_only=True)
class RuleTreeWithSecondConclusion(RuleTree):
    """
    A rule tree in which some rules conclude a second time. The program must be refused
    when a number gets its label from a rule whose two labels differ.
    """

    second_labels: dict[str, str] = field(default_factory=dict, init=False)
    """
    The second label of each rule that concludes twice, by its first label.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.note_second_labels(rules=[self.first_rule, *self.next_rules])

    def note_second_labels(self, *, rules: list[Rule]) -> None:
        """
        Choose which rules conclude twice.

        :param rules: The rules to choose among, with those below them.
        """
        for rule in rules:
            if self.random.random() < 0.3:
                ending = self.random.choice(["", " again"])
                self.second_labels[rule.label] = f"{rule.label}{ending}"
            self.note_second_labels(rules=[*rule.refinements, *rule.alternatives])

    def write_conclusion(self, *, rule: Rule) -> None:
        super().write_conclusion(rule=rule)
        if rule.label in self.second_labels:
            second_rule = replace(rule, label=self.second_labels[rule.label])
            super().write_conclusion(rule=second_rule)

    def expected_answers(self) -> Answers:
        answers = super().expected_answers()
        if any(self.second_labels.get(label, label) != label for _, label in answers):
            return Answers([("refused",)])
        return answers

    def __str__(self) -> str:
        """
        :return: The rules and the second labels.
        """
        return f"{super().__str__()} and also {self.second_labels}"


# %% long rule trees


@dataclass(kw_only=True)
class LongRuleTree(RuleTree):
    """
    A rule tree of many branches, whose refinements and alternatives are written in turn
    in any order, before the rules that conclude in addition and their alternatives.
    """

    number_of_branches: int = 150
    """
    How many branches the first rule has, together with the rules that conclude in
    addition.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        kinds = self.random.choices(
            [refinement, alternative, next_rule],
            weights=[self.random.random() + 0.05 for _ in range(3)],
            k=self.number_of_branches,
        )
        rules = [self.create_branch(position=i) for i in range(len(kinds))]
        self.first_rule.refinements, self.first_rule.alternatives, self.next_rules = (
            [rule for rule, kind in zip(rules, kinds) if kind is wanted_kind]
            for wanted_kind in (refinement, alternative, next_rule)
        )
        self.give_alternatives_to_next_rules()

    def give_alternatives_to_next_rules(self) -> None:
        """
        Make some of the rules that conclude in addition alternatives of the one before.
        """
        chosen, self.next_rules = self.next_rules, []
        for rule in chosen:
            if self.next_rules and self.random.random() < 0.5:
                self.next_rules[-1].alternatives.append(rule)
                continue
            self.next_rules.append(rule)

    def create_branch(self, *, position: int) -> Rule:
        """
        :param position: The position of the branch among all of them.
        :return: A rule that holds for few numbers, so that late branches matter too.
        """
        numbers = self.random.sample(self.numbers, self.random.choice([0, 0, 0, 0, 1]))
        return Rule(label=f"rule {position}", numbers=numbers)

    def write_branches(self, *, query: Query, rule: Rule) -> None:
        """
        Like :meth:`RuleTree.write_branches`, with the two kinds of branches mixed.
        """
        kinds = [refinement] * len(rule.refinements) + [alternative] * len(
            rule.alternatives
        )
        self.random.shuffle(kinds)
        refinements, alternatives = iter(rule.refinements), iter(rule.alternatives)
        for kind in kinds:
            branch = next(refinements if kind is refinement else alternatives)
            self.write_branch(query=query, rule=branch, kind=kind)


# %% conditions written with Python's own words


class PythonCondition(StrEnum):
    """
    A condition on a number that asks Python itself whether a comparison holds.
    """

    CHAIN = "low < number < high"
    CONJUNCTION = "low < number and number < high"
    DISJUNCTION = "number < low or number > high"
    NEGATION = "not number < low"

    def holds(self, *, number: Any, low: int, high: int) -> Any:
        """
        :param number: The number, or a variable for it.
        :param low: The lower bound.
        :param high: The upper bound.
        :return: What Python makes of the condition.
        """
        match self:
            case PythonCondition.CHAIN:
                return low < number < high
            case PythonCondition.CONJUNCTION:
                return low < number and number < high
            case PythonCondition.DISJUNCTION:
                return number < low or number > high
            case PythonCondition.NEGATION:
                return not number < low


@dataclass(kw_only=True)
class ConditionInPythonWords(RandomProgram):
    """
    A query whose condition is joined by Python instead of by the query language, which
    must be refused or mean what it says.
    """

    condition: PythonCondition = field(init=False)
    """
    The condition of the query.
    """
    low: int = field(init=False)
    """
    The lower bound in the condition.
    """
    high: int = field(init=False)
    """
    The upper bound in the condition.
    """

    def __post_init__(self) -> None:
        self.condition = self.random.choice(list(PythonCondition))
        self.low, self.high = sorted(self.random.choices(range(6), k=2))

    def expected_answers(self) -> Answers:
        return Answers(
            (number,)
            for number in self.numbers
            if self.condition.holds(number=number, low=self.low, high=self.high)
        )

    def actual_answers(self) -> Answers:
        number = variable(int, domain=self.numbers)
        query = entity(number).where(
            self.condition.holds(number=number, low=self.low, high=self.high)
        )
        return Answers((answer,) for answer in query.tolist())

    def __str__(self) -> str:
        """
        :return: The condition and its bounds.
        """
        return f"{self.condition} with low {self.low} and high {self.high}"


# %% variables over a query


class Comparison(StrEnum):
    """
    How a condition compares two numbers.
    """

    LESS = "<"
    EQUAL = "=="
    UNEQUAL = "!="

    def holds(self, left: Any, right: Any) -> Any:
        """
        :param left: The left number, or a variable for it.
        :param right: The right number, or a variable for it.
        :return: Whether the comparison holds, or the condition that says so.
        """
        functions = {
            Comparison.LESS: operator.lt,
            Comparison.EQUAL: operator.eq,
            Comparison.UNEQUAL: operator.ne,
        }
        return functions[self](left, right)


@dataclass(kw_only=True)
class VariablesOverOneQuery(RandomProgram):
    """
    Two variables over the same query, which take its answers independently.
    """

    inner_numbers: list[int] = field(init=False)
    """
    The numbers the query gives.
    """
    comparison: Comparison = field(init=False)
    """
    The condition on the two variables.
    """

    def __post_init__(self) -> None:
        self.inner_numbers = self.random.sample(self.numbers, self.random.randint(1, 4))
        self.comparison = self.random.choice(list(Comparison))

    def expected_answers(self) -> Answers:
        return Answers(
            (left, right)
            for left, right in product(self.inner_numbers, repeat=2)
            if self.comparison.holds(left, right)
        )

    def actual_answers(self) -> Answers:
        number = variable(int, domain=self.numbers)
        query = an(entity(number).where(in_(number, self.inner_numbers)))
        left, right = variable(int, domain=query), variable(int, domain=query)
        pairs = set_of(left, right).where(self.comparison.holds(left, right))
        return Answers((row[left], row[right]) for row in pairs.tolist())

    def __str__(self) -> str:
        """
        :return: The numbers and the condition.
        """
        return f"left {self.comparison} right over {sorted(self.inner_numbers)}"


@dataclass(kw_only=True)
class VariableOverLimitedQuery(RandomProgram):
    """
    A variable over a query that gives only its first answers.
    """

    limit: int = field(init=False)
    """
    How many answers the query gives.
    """

    def __post_init__(self) -> None:
        self.limit = self.random.randint(1, len(self.numbers))

    def expected_answers(self) -> Answers:
        return Answers((number,) for number in self.numbers[: self.limit])

    def actual_answers(self) -> Answers:
        number = variable(int, domain=self.numbers)
        limited = variable(int, domain=an(entity(number)).limit(n=self.limit))
        return Answers((answer,) for answer in an(entity(limited)).tolist())

    def __str__(self) -> str:
        """
        :return: The limit.
        """
        return f"the first {self.limit} of {self.numbers}"


@dataclass(kw_only=True)
class VariablesOverRows(VariablesOverOneQuery):
    """
    Two variables over a query for two numbers, whose rows they take whole.
    """

    compares_rows: bool = field(init=False)
    """
    Whether the condition compares the rows, rather than their first numbers.
    """

    def __post_init__(self) -> None:
        super().__post_init__()
        self.compares_rows = (
            self.comparison is not Comparison.LESS and self.random.random() < 0.5
        )

    def expected_answers(self) -> Answers:
        rows = list(product(self.inner_numbers, self.numbers))
        return Answers(
            (*left, *right)
            for left, right in product(rows, repeat=2)
            if (
                self.comparison.holds(left, right)
                if self.compares_rows
                else self.comparison.holds(left[0], right[0])
            )
        )

    def actual_answers(self) -> Answers:
        first = variable(int, domain=self.numbers)
        second = variable(int, domain=self.numbers)
        query = set_of(first, second).where(in_(first, self.inner_numbers))
        left, right = variable_from(query), variable_from(query)
        condition = (
            self.comparison.holds(left, right)
            if self.compares_rows
            else self.comparison.holds(left[first], right[first])
        )
        return Answers(
            (
                pair[left][first],
                pair[left][second],
                pair[right][first],
                pair[right][second],
            )
            for pair in set_of(left, right).where(condition).tolist()
        )

    def __str__(self) -> str:
        """
        :return: The numbers, the condition and what it compares.
        """
        compared = "rows" if self.compares_rows else "first numbers"
        return f"{super().__str__()}, comparing {compared}"


# %% comparison


@dataclass(kw_only=True)
class ProgramReport:
    """
    What the programs of one kind gave.
    """

    kind: type[RandomProgram]
    """
    The kind of program.
    """
    number_of_programs: int = 0
    """
    How many programs were compared.
    """
    wrong_programs: list[str] = field(default_factory=list)
    """
    The programs that gave other answers than expected.
    """
    raised_errors: list[str] = field(default_factory=list)
    """
    The errors of the programs that raised one.
    """

    def __enter__(self) -> Self:
        self.number_of_programs += 1
        return self

    def __exit__(
        self,
        error_type: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        """
        Note an error a program raised, so that the next program can run.
        """
        if error_type is None or not issubclass(error_type, Exception):
            return False
        self.raised_errors.append(error_type.__name__)
        return True

    def compare_program(self, *, seed: int) -> None:
        """
        :param seed: What every choice of the program follows from.
        """
        with self:
            program = self.kind(random=Random(seed))
            expected, actual = program.expected_answers(), program.actual_answers()
            if expected != actual:
                self.wrong_programs.append(
                    f"{program}\n      missing {dict(expected - actual)}"
                    f"\n      too many {dict(actual - expected)}"
                )

    def __str__(self) -> str:
        """
        :return: The counts, and the shortest wrong program.
        """
        errors = dict(Counter(self.raised_errors))
        text = (
            f"{self.kind.__name__}: {len(self.wrong_programs)} wrong and "
            f"{len(self.raised_errors)} raised an error {errors or ''}"
            f"of {self.number_of_programs}"
        )
        if self.wrong_programs:
            text += f"\n   {min(self.wrong_programs, key=len)}"
        return text


if __name__ == "__main__":
    number_of_programs = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    for kind in recursive_subclasses(RandomProgram):
        report = ProgramReport(kind=kind)
        for seed in range(number_of_programs):
            report.compare_program(seed=seed)
        print(report)
