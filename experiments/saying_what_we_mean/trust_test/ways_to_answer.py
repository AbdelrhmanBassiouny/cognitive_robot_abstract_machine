"""
The ways to answer the questions of the trust test that need no language model.
"""

from __future__ import annotations

import itertools
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import krrood.ontomatic  # noqa: F401  (EQL does not load without it)
from conditions import (
    Comparison,
    Condition,
    Every,
    Fact,
    FactHolds,
    Opposite,
    Relation,
)
from edited_kitchen import EditedKitchen
from krrood.entity_query_language.factories import get_false_statements
from krrood.entity_query_language.operators.core_logical_operators import (
    AND,
    flatten_operands,
)
from laws import KitchenLaws, number
from read_eql import EqlReading
from situation import Situation
from solver import Solver
from trust_questions import (
    BlameQuestion,
    ClashQuestion,
    PairedGoal,
    Question,
    SafetyQuestion,
)
from written_goals import Language

# %% answers


@dataclass(kw_only=True)
class Reply:
    """
    An answer to a question about goals.
    """

    is_right: bool
    """
    Whether it is the right one.
    """

    said: str
    """
    What was said, for the record.
    """


@dataclass(kw_only=True)
class WayToAnswer(ABC):
    """
    A way to answer questions about goals in one notation.
    """

    language: Language
    """
    The notation it is given the goals in.
    """

    def answer(self, *, question: Question, laws: KitchenLaws) -> Reply | None:
        """
        :param question: A question.
        :param laws: The laws of the kitchen it is about.
        :return: The answer, None if this way has no means to give one.
        """
        match question:
            case ClashQuestion():
                pair = self.clash_in(goals=question.goals, laws=laws)
                if pair is None:
                    return None
                is_right = pair in question.clashing if pair else not question.clashing
                return Reply(is_right=is_right, said=f"clash: {sorted(pair)}")
            case SafetyQuestion():
                allows = self.allows(
                    goal=question.goals[0], forbidden=question.forbidden, laws=laws
                )
                if allows is None:
                    return None
                return Reply(
                    is_right=allows is question.is_allowed, said=f"allows: {allows}"
                )
            case BlameQuestion():
                blamed = self.blamed_in(question=question, laws=laws)
                if blamed is None:
                    return None
                named = sorted(question.facts.index(fact) + 1 for fact in blamed)
                return Reply(
                    is_right=blamed == question.blamed, said=f"to blame: {named}"
                )
        return None

    @abstractmethod
    def clash_in(
        self, *, goals: list[PairedGoal], laws: KitchenLaws
    ) -> set[int] | None:
        """
        :param goals: Several goals.
        :param laws: The laws of the kitchen.
        :return: The positions of two that cannot hold together, empty if all can, None if
            this way cannot tell.
        """

    @abstractmethod
    def allows(
        self, *, goal: PairedGoal, forbidden: Condition, laws: KitchenLaws
    ) -> bool | None:
        """
        :param goal: A goal.
        :param forbidden: What a rule forbids.
        :param laws: The laws of the kitchen.
        :return: Whether the goal can hold in a forbidden kitchen, None if this way cannot
            tell.
        """

    @abstractmethod
    def blamed_in(
        self, *, question: BlameQuestion, laws: KitchenLaws
    ) -> set[Fact] | None:
        """
        :param question: A kitchen in which a goal fails.
        :param laws: The laws of the kitchen.
        :return: The shown facts that rule the goal out, None if this way cannot tell.
        """


# %% reading the goal and asking a solver


@dataclass(kw_only=True)
class ReadAndSolve(WayToAnswer):
    """
    Reads the goals into the common form and lets a solver find the answer.
    """

    command: tuple[str, ...]
    """
    The program that solves.
    """

    def _is_possible_(self, *, conditions: list[Condition], laws: KitchenLaws) -> bool:
        """
        :param conditions: Conditions about the kitchen.
        :param laws: The laws of the kitchen.
        :return: Whether they can hold together.
        """
        verdict = Solver(laws=laws, command=self.command).ask(conditions=conditions)
        return bool(verdict.is_possible)

    def clash_in(
        self, *, goals: list[PairedGoal], laws: KitchenLaws
    ) -> set[int] | None:
        conditions = [
            goal.runnable(language=self.language).read(start=laws.start)
            for goal in goals
        ]
        verdict = Solver(laws=laws, command=self.command).ask(conditions=conditions)
        if verdict.is_possible:
            return set()
        for pair in itertools.combinations(verdict.clashing, 2):
            if not self._is_possible_(
                conditions=[conditions[index] for index in pair], laws=laws
            ):
                return set(pair)
        return set(verdict.clashing)

    def allows(
        self, *, goal: PairedGoal, forbidden: Condition, laws: KitchenLaws
    ) -> bool | None:
        condition = goal.runnable(language=self.language).read(start=laws.start)
        return self._is_possible_(conditions=[condition, forbidden], laws=laws)

    def blamed_in(
        self, *, question: BlameQuestion, laws: KitchenLaws
    ) -> set[Fact] | None:
        goal = question.goals[0].runnable(language=self.language)
        condition = goal.read(start=laws.start)
        return {
            fact
            for fact in question.facts
            if not self._is_possible_(
                conditions=[
                    condition,
                    as_it_is(fact=fact, kitchen=question.kitchen),
                ],
                laws=laws,
            )
        }


def as_it_is(*, fact: Fact, kitchen: Situation) -> Condition:
    """
    :param fact: A fact.
    :param kitchen: A kitchen.
    :return: That the fact has the value it has there.
    """
    value = fact.value_in(situation=kitchen)
    if not fact.relation.is_true_or_false:
        return number(fact=fact, comparison=Comparison.EQUAL, value=value)
    claim = FactHolds(fact=fact)
    return claim if value else Opposite(condition=claim)


# %% looking at each requirement


@dataclass(kw_only=True)
class EachRequirement(WayToAnswer):
    """
    Names what the requirements that failed ask about.

    EQL's own engine does this for goals in EQL; for Python, the goal is read into the
    common form first.
    """

    def clash_in(
        self, *, goals: list[PairedGoal], laws: KitchenLaws
    ) -> set[int] | None:
        return None

    def allows(
        self, *, goal: PairedGoal, forbidden: Condition, laws: KitchenLaws
    ) -> bool | None:
        return None

    def blamed_in(
        self, *, question: BlameQuestion, laws: KitchenLaws
    ) -> set[Fact] | None:
        goal = question.goals[0].runnable(language=self.language)
        if self.language is Language.PYTHON:
            failed = [
                requirement
                for requirement in requirements_of(
                    condition=goal.read(start=laws.start)
                )
                if not requirement.holds_in(situation=question.kitchen)
            ]
        else:
            reading = EqlReading(start=laws.start)
            failed = [
                laws.respell(condition=reading.condition_of(expression=statement))
                for part in flatten_operands(
                    goal.said_of(situation=question.kitchen), AND
                )
                for statement in get_false_statements(part)
            ]
        return {fact for requirement in failed for fact in requirement.facts()}


def requirements_of(*, condition: Condition) -> list[Condition]:
    """
    :param condition: A condition.
    :return: The conditions that all have to hold for it to hold.
    """
    if not isinstance(condition, Every):
        return [condition]
    return [
        requirement
        for part in condition.parts
        for requirement in requirements_of(condition=part)
    ]


# %% only running the goal


@dataclass(kw_only=True)
class TryOut(WayToAnswer):
    """
    Runs the goals on many kitchens, the recorded ones and changed copies of them, and
    believes what it sees.

    It never looks into a goal.
    """

    recorded: list[Situation]
    """
    The ways the kitchen was left.
    """

    amount: int = 2000
    """
    How many changed kitchens are made.
    """

    most_changes: int = 6
    """
    How many facts of one kitchen are changed at most.
    """

    seed: int = 1
    """
    Decides every draw.
    """

    kitchens: list[Situation] = field(default_factory=list)
    """
    All kitchens tried.
    """

    def _kitchens_(self, *, laws: KitchenLaws) -> list[Situation]:
        """
        :param laws: The laws of the kitchen.
        :return: The kitchens to try, made once.
        """
        if not self.kitchens:
            chance = random.Random(self.seed)
            facts = askable_facts(start=laws.start)
            self.kitchens = list(self.recorded)
            while len(self.kitchens) < len(self.recorded) + self.amount:
                chosen = chance.sample(facts, k=chance.randint(1, self.most_changes))
                edited = EditedKitchen.copy_of(situation=chance.choice(self.recorded))
                edited.set_all(
                    values={
                        fact: chance.choice(typical_values(relation=fact.relation))
                        for fact in chosen
                    }
                )
                if all(
                    law.holds_in(situation=edited.situation)
                    for law in laws.about(facts=set(chosen))
                ):
                    self.kitchens.append(edited.situation)
        return self.kitchens

    def clash_in(
        self, *, goals: list[PairedGoal], laws: KitchenLaws
    ) -> set[int] | None:
        ready = [goal.runnable(language=self.language) for goal in goals]
        together: set[frozenset[int]] = set()
        for kitchen in self._kitchens_(laws=laws):
            holding = [
                index
                for index, goal in enumerate(ready)
                if goal.holds_in(situation=kitchen)
            ]
            if len(holding) == len(goals):
                return set()
            together |= {frozenset(pair) for pair in itertools.combinations(holding, 2)}
        for pair in itertools.combinations(range(len(goals)), 2):
            if frozenset(pair) not in together:
                return set(pair)
        return {0}

    def allows(
        self, *, goal: PairedGoal, forbidden: Condition, laws: KitchenLaws
    ) -> bool | None:
        ready = goal.runnable(language=self.language)
        return any(
            forbidden.holds_in(situation=kitchen) and ready.holds_in(situation=kitchen)
            for kitchen in self._kitchens_(laws=laws)
        )

    def blamed_in(
        self, *, question: BlameQuestion, laws: KitchenLaws
    ) -> set[Fact] | None:
        ready = question.goals[0].runnable(language=self.language)
        good = [
            kitchen
            for kitchen in self._kitchens_(laws=laws)
            if ready.holds_in(situation=kitchen)
        ]
        return {
            fact
            for fact in question.facts
            if not self._holds_somewhere_with_(
                fact=fact,
                value=fact.value_in(situation=question.kitchen),
                goal=ready,
                good=good,
            )
        }

    def _holds_somewhere_with_(
        self, *, fact: Fact, value: float | bool, goal: object, good: list[Situation]
    ) -> bool:
        """
        :param fact: A fact.
        :param value: The value it is to have.
        :param goal: A goal, ready to be asked.
        :param good: Kitchens in which the goal holds.
        :return: Whether it still holds in one of them once the fact has that value.
        """
        for kitchen in good:
            edited = EditedKitchen.copy_of(situation=kitchen)
            edited.set(fact=fact, value=value)
            if goal.holds_in(situation=edited.situation):
                return True
        return False


def askable_facts(*, start: Situation) -> list[Fact]:
    """
    :param start: A kitchen.
    :return: Whatever a goal could ask about it, without looking at any goal.
    """
    things = [thing.name for thing in start.things]
    others = [*things, *(place.name for place in start.places), "floor"]
    facts = [
        Fact(relation=relation, subject=thing)
        for thing in things
        for relation in (Relation.TILT, Relation.HEIGHT, Relation.MOVED)
    ]
    for thing, other in itertools.product(things, others):
        if other not in things or thing < other:
            facts.append(
                Fact(relation=Relation.IS_TOUCHING, subject=thing, other=other)
            )
            if other != "floor":
                facts.append(Fact(relation=Relation.GAP, subject=thing, other=other))
        if other in things and thing < other:
            facts.append(
                Fact(relation=Relation.CENTRE_DISTANCE, subject=thing, other=other)
            )
    for thing, place in itertools.product(things, start.places):
        if place.openings:
            facts.append(
                Fact(relation=Relation.IS_INSIDE, subject=thing, other=place.name)
            )
    facts += [
        Fact(relation=Relation.OPENING, subject=place.name, other=door)
        for place in start.places
        for door in ("", *place.openings)
        if place.openings
    ]
    return facts


def typical_values(*, relation: Relation) -> list[float | bool]:
    """
    :param relation: A relation.
    :return: Values it is tried with by somebody who does not know the goal's limits.
    """
    if relation.is_true_or_false:
        return [True, False]
    return {
        Relation.OPENING: [0.0, 0.03, 0.2, 0.6, 1.0],
        Relation.TILT: [0.0, 10.0, 40.0, 90.0, 180.0],
        Relation.HEIGHT: [0.0, 0.5, 0.9, 1.4],
    }.get(relation, [0.0, 0.03, 0.1, 0.25, 0.5, 1.0, 2.0])
