"""
Runs what the EQL engine offers today for each of the five questions, unchanged and
without a language model, on the goals of the practice tasks.

python look_at_engine.py > engine_today.json
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "second_check"), str(HERE.parent)]

import krrood.ontomatic  # noqa: E402, F401  (EQL does not load without it)
from conditions import Condition, Every, Fact, Opposite, Relation  # noqa: E402
from krrood.entity_query_language.core.base_expressions import (  # noqa: E402
    OperationResult,
    SymbolicExpression,
)
from krrood.entity_query_language.evaluation import (  # noqa: E402
    create_default_evaluation_context,
)
from krrood.entity_query_language.evaluation_context import (  # noqa: E402
    EvaluationObserver,
)
from krrood.entity_query_language.factories import (  # noqa: E402
    and_,
    evaluate_condition,
    get_false_statements,
    literal,
    not_,
    or_,
)
from krrood.entity_query_language.ground_term import (  # noqa: E402
    BoundValueTerm,
    CallTerm,
    GroundTerm,
    LiveTermReader,
    TermValue,
)
from krrood.entity_query_language.operators.core_logical_operators import (  # noqa: E402
    AND,
    flatten_operands,
)
from krrood.entity_query_language.verbalization.pipeline import (  # noqa: E402
    verbalize_expression,
)
from krrood.entity_query_language.predicate import Predicate  # noqa: E402
from krrood.exceptions import DataclassException  # noqa: E402
from laws import KitchenLaws  # noqa: E402
from prepare_questions import PracticeTask  # noqa: E402
from read_eql import EqlReading, fact_asked  # noqa: E402
from situation import Situation  # noqa: E402
from small_world import SmallWorld  # noqa: E402
from trust_questions import TriedGoal  # noqa: E402
from written import ExistingGoal, ExistingGoals  # noqa: E402
from written_goals import Kitchen, Language, holds  # noqa: E402

# %% a goal with its small world


@dataclass(kw_only=True)
class TriedEqlGoal:
    """
    An EQL goal with what it says of every kitchen of its small world.
    """

    goal: ExistingGoal
    """
    The goal.
    """

    condition: Condition
    """
    What was read from it.
    """

    world: SmallWorld
    """
    The kitchens that matter to it.
    """

    verdicts: TriedGoal
    """
    What it says of each.
    """

    def expression_in(self, *, situation: Situation) -> SymbolicExpression:
        """
        :param situation: A kitchen.
        :return: The goal as an EQL condition about it.
        """
        return self.goal.said_of(situation=situation)

    def facts_of(self, *, expression: SymbolicExpression) -> set[Fact]:
        """
        :param expression: A part of the goal.
        :return: The facts it asks about.
        """
        laws = self.world.laws
        part = EqlReading(start=laws.start).condition_of(expression=expression)
        return {laws.same_fact(fact=fact) for fact in part.facts()}


def tried_goals(*, goals: ExistingGoals, tasks: list[str]) -> Iterator[TriedEqlGoal]:
    """
    :param goals: All goals.
    :param tasks: The tasks to take goals from.
    :return: Their EQL goals whose small world can be tried out completely.
    """
    for goal in goals.goals:
        if goal.language is not Language.EQL or goal.task not in tasks:
            continue
        start = goals.house(task=goal.task).start
        try:
            condition = goal.read(start=start)
        except Exception:
            continue
        world = SmallWorld(
            conditions=[condition], laws=KitchenLaws(start=start), kitchen=start
        )
        if not world.is_complete or world.size > 20000:
            continue
        verdicts = [
            (values, condition.holds_with(answer=values.__getitem__))
            for values in world.possible_values()
        ]
        yield TriedEqlGoal(
            goal=goal,
            condition=condition,
            world=world,
            verdicts=TriedGoal(world=world, verdicts=verdicts),
        )


# %% why not


@dataclass(kw_only=True)
class WhyNotCount:
    """
    How often the engine names exactly the facts that are to blame.
    """

    outcomes: Counter = field(default_factory=Counter)
    """
    By way of asking, number of facts to blame and outcome, how many kitchens.
    """

    def add(self, *, tried: TriedEqlGoal, chance: random.Random) -> None:
        """
        :param tried: A goal.
        :param chance: Draws the failing kitchens.
        """
        failing: dict[int, list[dict[Fact, float | bool]]] = {}
        for values in tried.world.possible_values():
            if not tried.condition.holds_with(answer=values.__getitem__):
                amount = len(tried.verdicts.to_blame(values=values))
                failing.setdefault(amount, []).append(values)
        for amount in (1, 2, 3):
            if amount not in failing:
                continue
            values = chance.choice(failing[amount])
            blamed = tried.verdicts.to_blame(values=values)
            kitchen = tried.world.kitchen_with(values=values)
            condition = tried.expression_in(situation=kitchen)
            one_by_one = [
                statement
                for part in flatten_operands(condition, AND)
                for statement in get_false_statements(part)
            ]
            named = {
                "one call": get_false_statements(condition),
                "each requirement on its own": one_by_one,
            }
            for way, statements in named.items():
                facts = {
                    fact
                    for statement in statements
                    for fact in tried.facts_of(expression=statement)
                }
                self.outcomes[f"{way}, {amount} to blame: {_match(facts, blamed)}"] += 1


def _match(named: set[Fact], blamed: set[Fact]) -> str:
    """
    :param named: The facts an answer names.
    :param blamed: The facts that are to blame.
    :return: How the two compare.
    """
    if named == blamed:
        return "exactly these"
    if named < blamed:
        return "only some of them"
    return "all, and others too" if named > blamed else "others instead"


# %% stepping in


@dataclass(kw_only=True)
class Pretending(LiveTermReader):
    """
    Reads every fact as it is, except for one that is taken to be something else.
    """

    fact: Fact
    """
    The fact that is replaced.
    """

    value: float | bool
    """
    What it is taken to be.
    """

    laws: KitchenLaws
    """
    Know the one spelling of a fact.
    """

    asked: list[Fact] = field(default_factory=list)
    """
    What was asked, in order.
    """

    def value_of_term(self, *, term: GroundTerm) -> TermValue | None:
        if not isinstance(term, CallTerm):
            return super().value_of_term(term=term)
        if isinstance(term, BoundValueTerm):
            if issubclass(term.callee, Predicate):
                return super().value_of_term(term=term)
            relation, given = term.callee, dict(term.arguments.keyword)
        else:
            relation = type(term.arguments.positional[0])
            given = vars(term.arguments.positional[0])
        fact = self.laws.same_fact(fact=fact_asked(asked=relation, given=given))
        self.asked.append(fact)
        if fact == self.fact:
            return TermValue(value=self.value)
        return super().value_of_term(term=term)


@dataclass(kw_only=True)
class StoppedOnPurpose(DataclassException):
    """
    An evaluation was ended before one of its parts.
    """

    def error_message(self) -> str:
        return "The evaluation was stopped on purpose."

    def suggest_correction(self) -> str:
        return "Go on with what is known so far."


@dataclass(kw_only=True)
class Stopping(EvaluationObserver):
    """
    Ends an evaluation just before a certain part of it is worked out.
    """

    before: SymbolicExpression
    """
    The part that is not to be worked out.
    """

    def on_evaluate_enter(
        self, *, expression: SymbolicExpression, sources: OperationResult | None = None
    ) -> None:
        if expression is self.before:
            raise StoppedOnPurpose()


@dataclass(kw_only=True)
class Replacing(EvaluationObserver):
    """
    Puts another requirement in the place of one while the first is being worked out.
    """

    old: SymbolicExpression
    """
    The requirement that goes.
    """

    new: SymbolicExpression
    """
    The requirement that comes.
    """

    is_done: bool = False
    """
    Whether it has been replaced.
    """

    def on_result_yielded(
        self, *, expression: SymbolicExpression, result: OperationResult
    ) -> None:
        if not self.is_done:
            self.is_done = True
            self.old._parent_._replace_child_(old_child=self.old, new_child=self.new)


@dataclass(kw_only=True)
class SteppingInCount:
    """
    How often stepping into an evaluation does what it should and nothing else.
    """

    outcomes: Counter = field(default_factory=Counter)
    """
    By kind of step and outcome, how many kitchens.
    """

    def add(self, *, tried: TriedEqlGoal, chance: random.Random) -> None:
        """
        :param tried: A goal.
        :param chance: Draws the kitchens.
        """
        everything = list(tried.world.possible_values())
        for values in chance.sample(everything, k=min(5, len(everything))):
            kitchen = tried.world.kitchen_with(values=values)
            self._pretend_(tried=tried, values=values, kitchen=kitchen, chance=chance)
            self._replace_(tried=tried, values=values, kitchen=kitchen, chance=chance)
            self._stop_(tried=tried, kitchen=kitchen)

    def _pretend_(
        self,
        *,
        tried: TriedEqlGoal,
        values: dict[Fact, float | bool],
        kitchen: Situation,
        chance: random.Random,
    ) -> None:
        """
        Takes one fact for something else without touching the kitchen.

        :param tried: A goal.
        :param values: The facts of a kitchen.
        :param kitchen: The kitchen.
        :param chance: Draws the fact.
        """
        fact = chance.choice(sorted(values))
        other = chance.choice(tried.world.values[fact])
        reader = Pretending(fact=fact, value=other, laws=tried.world.laws)
        said = evaluate_condition(tried.expression_in(situation=kitchen), state=reader)
        changed = values | {fact: other}
        right = tried.condition.holds_with(answer=changed.__getitem__)
        self.outcomes[
            f"take one fact for something else: {_rightness(said, right)}"
        ] += 1

    def _replace_(
        self,
        *,
        tried: TriedEqlGoal,
        values: dict[Fact, float | bool],
        kitchen: Situation,
        chance: random.Random,
    ) -> None:
        """
        Puts the opposite of a requirement in its place, before and during an
        evaluation.

        :param tried: A goal.
        :param values: The facts of a kitchen.
        :param kitchen: The kitchen.
        :param chance: Draws the requirement.
        """
        reading = EqlReading(start=tried.world.laws.start)
        parts = [
            tried.world.laws.respell(condition=reading.condition_of(expression=part))
            for part in flatten_operands(tried.expression_in(situation=kitchen), AND)
        ]
        if len(parts) < 3:
            return
        position = chance.randrange(2, len(parts))
        parts[position] = Opposite(condition=parts[position])
        right = Every(parts=tuple(parts)).holds_with(answer=values.__getitem__)
        for moment in ("before", "during"):
            condition = tried.expression_in(situation=kitchen)
            old = flatten_operands(condition, AND)[position]
            new = not_(
                flatten_operands(tried.expression_in(situation=kitchen), AND)[position]
            )
            context = create_default_evaluation_context()
            if moment == "before":
                old._parent_._replace_child_(old_child=old, new_child=new)
            else:
                context.observers.append(Replacing(old=old, new=new))
            results = condition._evaluate_in_new_context_(evaluation_context=context)
            said = any(result.is_true for result in results)
            self.outcomes[
                f"replace a requirement {moment} an evaluation: {_rightness(said, right)}"
            ] += 1

    def _stop_(self, *, tried: TriedEqlGoal, kitchen: Situation) -> None:
        """
        Stops before the second requirement, so that only the first may be asked about.

        :param tried: A goal.
        :param kitchen: A kitchen.
        """
        condition = tried.expression_in(situation=kitchen)
        requirements = flatten_operands(condition, AND)
        if len(requirements) < 2:
            return
        context = create_default_evaluation_context()
        reader = Pretending(
            fact=Fact(relation=Relation.RADIUS, subject=""),
            value=0.0,
            laws=tried.world.laws,
        )
        context.term_reader = reader
        context.observers.append(Stopping(before=requirements[1]))
        try:
            list(condition._evaluate_in_new_context_(evaluation_context=context))
            ending = "ran to its end, since the first requirement failed"
        except StoppedOnPurpose:
            ending = "stopped"
        allowed = tried.facts_of(expression=requirements[0])
        asked = {fact for fact in reader.asked if fact.relation is not Relation.RADIUS}
        clean = "nothing else asked" if asked <= allowed else "ASKED MORE"
        self.outcomes[f"stop before the second requirement: {ending}, {clean}"] += 1


def _rightness(said: bool, right: bool) -> str:
    """
    :param said: What came out.
    :param right: What should have.
    :return: Whether they agree.
    """
    return "right" if said is right else "wrong"


# %% saying it back


@dataclass(kw_only=True)
class SentenceCount:
    """
    How many goals EQL puts into words, and how many different goals get the same words.
    """

    outcomes: Counter = field(default_factory=Counter)
    """
    By outcome, how many goals.
    """

    reasons: Counter = field(default_factory=Counter)
    """
    Why there were no words.
    """

    lengths: list[int] = field(default_factory=list)
    """
    The number of words of each sentence.
    """

    sentences: dict[tuple[str, str], list[Condition]] = field(default_factory=dict)
    """
    By task and sentence, the goals that are put into it.
    """

    def add(self, *, goal: ExistingGoal, start: Situation) -> None:
        """
        :param goal: An EQL goal.
        :param start: The kitchen it is about.
        """
        try:
            condition = goal.said_of(situation=start)
            read = goal.read(start=start)
        except Exception:
            return
        try:
            sentence = verbalize_expression(condition)
        except Exception as reason:
            self.outcomes["no words"] += 1
            self.reasons[f"{type(reason).__name__}: {str(reason).splitlines()[0]}"] += 1
            return
        self.outcomes["put into words"] += 1
        self.lengths.append(len(sentence.split()))
        self.sentences.setdefault((goal.task, sentence), []).append(read)

    def same_words_for_different_goals(self, *, goals: ExistingGoals) -> int:
        """
        :param goals: All goals, with the kitchens.
        :return: How many sentences stand for goals that decide some kitchen differently.
        """
        amount = 0
        for (task, _), conditions in self.sentences.items():
            house = goals.house(task=task)
            verdicts = {
                tuple(
                    condition.holds_in(situation=end.situation)
                    for end in house.end_states
                )
                for condition in conditions
            }
            amount += len(verdicts) > 1
        return amount


# %% many goals together


def largest_that_works() -> dict[str, int]:
    """
    :return: By connective, how many conditions can be combined and evaluated, as Python's
        own limit on nested calls stands.
    """
    largest = {}
    for name, combine in (("and_", and_), ("or_", or_)):
        works = 1
        while works < 5000:
            conditions = [
                literal(number) > (-1 if combine is and_ else number)
                for number in range(works + 1)
            ]
            try:
                holds(answer=combine(*conditions))
            except RecursionError:
                break
            works += 1
        largest[name] = works
    return largest


# %% everything


def main() -> None:
    """
    Tries every offer of the engine and writes what came out.
    """
    goals = ExistingGoals(folder=HERE.parent / "second_check")
    practice = [task.value for task in PracticeTask]
    chance = random.Random(1)
    why_not, stepping_in, words = WhyNotCount(), SteppingInCount(), SentenceCount()
    amount = 0
    for tried in tried_goals(goals=goals, tasks=practice):
        amount += 1
        why_not.add(tried=tried, chance=chance)
        stepping_in.add(tried=tried, chance=chance)
    for goal in goals.goals:
        if goal.language is Language.EQL:
            words.add(goal=goal, start=goals.house(task=goal.task).start)
    lengths = sorted(words.lengths)
    print(
        json.dumps(
            {
                "practice tasks": practice,
                "goals tried on every kitchen of their small world": amount,
                "why not": dict(sorted(why_not.outcomes.items())),
                "stepping in": dict(sorted(stepping_in.outcomes.items())),
                "saying it back, goals of all tasks": dict(words.outcomes),
                "why there were no words": dict(words.reasons.most_common()),
                "words in a sentence: middle, longest": [
                    lengths[len(lengths) // 2],
                    lengths[-1],
                ],
                "different sentences": len(words.sentences),
                "sentences shared by goals that decide differently": (
                    words.same_words_for_different_goals(goals=goals)
                ),
                "most conditions combined": largest_that_works(),
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
