"""
Makes the questions of the trust test out of goals that were already written: every
question exists with its goals in Python and in EQL, and its right answer is found by
trying out every kitchen that matters, never by the solver.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cached_property

from conditions import Comparison, Condition, Fact, FactHolds, Relation
from krrood.exceptions import DataclassException
from laws import KitchenLaws, number
from situation import Situation
from small_world import SmallWorld
from two_notations import GoalText
from written import ExistingGoal, ExistingGoals
from written_goals import Language

# %% a goal in both notations


@dataclass(kw_only=True, eq=False)
class PairedGoal:
    """
    One goal in Python and in EQL, one of them as it was written.
    """

    source: ExistingGoal
    """
    The goal as it was written.
    """

    texts: dict[Language, GoalText]
    """
    Its code in either notation, without remarks.
    """

    condition: Condition
    """
    What was read from it.
    """

    verdicts: tuple[bool, ...]
    """
    What it says of the recorded kitchens.
    """

    def runnable(self, *, language: Language) -> ExistingGoal:
        """
        :param language: A notation.
        :return: The goal in it, ready to be asked.
        """
        return self._runnable_[language]

    @cached_property
    def _runnable_(self) -> dict[Language, ExistingGoal]:
        """
        :return: The goal in either notation, ready to be asked.
        """
        return {
            language: ExistingGoal(
                language=language,
                task=self.source.task,
                written_by=self.source.written_by,
                name="goal",
                code=text.code,
            )
            for language, text in self.texts.items()
        }

    def holds_in(self, *, situation: Situation) -> bool:
        """
        :param situation: A kitchen.
        :return: Whether the goal holds there, found by running its Python version.
        """
        return self.runnable(language=Language.PYTHON).holds_in(situation=situation)


# %% questions


@dataclass(kw_only=True)
class Question:
    """
    Something that can be asked about goals, and its right answer.
    """

    task: str
    """
    The task the goals are for.
    """

    goals: list[PairedGoal]
    """
    The goals it is about.
    """


@dataclass(kw_only=True)
class ClashQuestion(Question):
    """
    Can all these goals hold at the same time?
    """

    clashing: list[set[int]]
    """
    The positions of every two goals that cannot hold together, none if all can.
    """

    witness: Situation | None = None
    """
    A kitchen in which all of them hold, if there is one.
    """


@dataclass(kw_only=True)
class SafetyQuestion(Question):
    """
    Can the goal hold in a kitchen that a safety rule forbids?
    """

    rule: str
    """
    What the rule forbids, in words.
    """

    forbidden: Condition
    """
    The same as a condition.
    """

    is_allowed: bool
    """
    Whether the goal holds in some such kitchen.
    """


@dataclass(kw_only=True)
class BlameQuestion(Question):
    """
    Which facts of this kitchen alone rule the goal out?
    """

    kitchen: Situation
    """
    A kitchen in which the goal fails.
    """

    facts: list[Fact]
    """
    The facts to choose from, some of which the goal does not ask about.
    """

    blamed: set[Fact]
    """
    The facts that rule the goal out as long as they stay as they are.
    """


@dataclass(kw_only=True)
class WordsQuestion(Question):
    """
    Does a reader of words for the goal decide kitchens as the goal does?
    """

    kitchens: list[Situation]
    """
    The kitchens to decide on.
    """

    facts: list[Fact]
    """
    What is told of each kitchen.
    """

    verdicts: list[bool]
    """
    What the goal says of each.
    """


# %% making them


@dataclass(kw_only=True)
class NotEnoughGoals(DataclassException):
    """
    A task has no goals that a certain question can be made of.
    """

    task: str
    """
    The name of the task.
    """

    wanted: str
    """
    What was looked for.
    """

    def error_message(self) -> str:
        return f"{self.task} has no goals for this: {self.wanted}."

    def suggest_correction(self) -> str:
        return "Leave the question out for this task and say so."


@dataclass(kw_only=True)
class NoPossibleKitchen(DataclassException):
    """
    The laws leave no kitchen to try, although there always is one.
    """

    task: str
    """
    The name of the task.
    """

    facts: list[Fact]
    """
    What was asked about.
    """

    def error_message(self) -> str:
        return f"No possible kitchen was found for {self.task} and {self.facts}."

    def suggest_correction(self) -> str:
        return "Look for a law whose limits the tried values never reach."


@dataclass(kw_only=True)
class QuestionMaker:
    """
    Makes the questions of one task.
    """

    goals: ExistingGoals
    """
    All goals that were written.
    """

    task: str
    """
    The task.
    """

    seed: int = 1
    """
    Decides every draw.
    """

    largest_world: int = 20000
    """
    How many kitchens are tried out at most to find one right answer.
    """

    unrelated_facts: int = 4
    """
    How many facts that do not matter are shown beside those that do.
    """

    chance: random.Random = field(init=False)
    """
    Draws goals, rules and kitchens.
    """

    def __post_init__(self) -> None:
        self.chance = random.Random(f"{self.task} {self.seed}")

    @cached_property
    def start(self) -> Situation:
        """
        :return: The kitchen of the task before anything was done.
        """
        return self.goals.house(task=self.task).start

    @cached_property
    def recorded(self) -> list[Situation]:
        """
        :return: The ways the kitchen was left.
        """
        house = self.goals.house(task=self.task)
        return [end.situation for end in house.end_states]

    @cached_property
    def laws(self) -> KitchenLaws:
        """
        :return: The laws of this kitchen.
        """
        return KitchenLaws(start=self.start)

    @cached_property
    def pool(self) -> list[PairedGoal]:
        """
        :return: The goals that exist in both notations, decide every recorded kitchen the
            same in both, and are read right. Goals of the same meaning may occur twice.
        """
        found: dict[str, PairedGoal] = {}
        for goal in self.goals.goals:
            if goal.task != self.task:
                continue
            paired = self._paired_(goal=goal)
            if paired is not None:
                found.setdefault(paired.texts[Language.PYTHON].code, paired)
        return list(found.values())

    def _paired_(self, *, goal: ExistingGoal) -> PairedGoal | None:
        """
        :param goal: A goal.
        :return: It in both notations, None if one of them is missing or differs.
        """
        try:
            text = GoalText.cut_out(
                language=goal.language, code=goal.code, name=goal.name, new_name="goal"
            )
            other = text.in_the_other_notation()
            paired = PairedGoal(
                source=goal,
                texts={text.language: text, other.language: other},
                condition=goal.read(start=self.start),
                verdicts=tuple(goal.holds_in(situation=end) for end in self.recorded),
            )
            for language in Language:
                runnable = paired.runnable(language=language)
                condition = runnable.read(start=self.start)
                for situation, verdict in zip(self.recorded, paired.verdicts):
                    if runnable.holds_in(situation=situation) is not verdict:
                        return None
                    if condition.holds_in(situation=situation) is not verdict:
                        return None
        except Exception:
            return None
        return paired

    def world_of(
        self, *, conditions: list[Condition], kitchen: Situation | None = None
    ) -> SmallWorld | None:
        """
        :param conditions: Goals or rules.
        :param kitchen: Where all else is taken from, the start unless given.
        :return: Every kitchen that matters to them, None if those are too many.
        """
        world = SmallWorld(
            conditions=conditions, laws=self.laws, kitchen=kitchen or self.start
        )
        if not world.is_complete or world.size > self.largest_world:
            return None
        if next(world.possible_values(), None) is None:
            raise NoPossibleKitchen(task=self.task, facts=world.facts)
        return world

    # %% goals that clash

    def clash_question(self, *, size: int, has_clash: bool) -> ClashQuestion:
        """
        :param size: How many goals.
        :param has_clash: Whether two of them exclude each other.
        :return: A question. No recorded kitchen fulfils all its goals either way.
        """
        for first, second in self._drawn_pairs_():
            if any(map(min, zip(first.verdicts, second.verdicts))):
                continue
            if self.world_of(conditions=[first.condition, second.condition]) is None:
                continue
            witness = self._common_kitchen_(first=first, second=second)
            if (witness is None) is not has_clash:
                continue
            question = (
                self._with_clash_(first=first, second=second, size=size)
                if has_clash
                else self._without_clash_(first=first, second=second, size=size)
            )
            if question is not None:
                return question
        raise NotEnoughGoals(task=self.task, wanted=f"{size} goals, clash {has_clash}")

    def _drawn_pairs_(self) -> Iterator[tuple[PairedGoal, PairedGoal]]:
        """
        :return: Every two goals that trying out can settle, in an order drawn by lot.
        """
        settled = [
            goal for goal in self.pool if self.world_of(conditions=[goal.condition])
        ]
        pairs = list(itertools.permutations(settled, 2))
        self.chance.shuffle(pairs)
        yield from pairs[:3000]

    def _common_kitchen_(
        self, *, first: PairedGoal, second: PairedGoal, base: Situation | None = None
    ) -> Situation | None:
        """
        :param first: A goal.
        :param second: Another one.
        :param base: Where all else is taken from.
        :return: A kitchen in which both hold, None if there is none or they ask too much.
        """
        world = self.world_of(
            conditions=[first.condition, second.condition], kitchen=base
        )
        if world is None:
            return None
        for values in world.possible_values():
            kitchen = world.kitchen_with(values=values)
            if first.holds_in(situation=kitchen) and second.holds_in(situation=kitchen):
                return kitchen
        return None

    def _is_possible_(self, *, kitchen: Situation, goals: list[PairedGoal]) -> bool:
        """
        :param kitchen: An edited kitchen.
        :param goals: What is asked about it.
        :return: Whether it breaks no law that concerns them.
        """
        facts = {fact for goal in goals for fact in goal.condition.facts()}
        return all(
            law.holds_in(situation=kitchen) for law in self.laws.about(facts=facts)
        )

    def _companions_(
        self, *, kitchen: Situation, size: int, without: list[PairedGoal]
    ) -> list[PairedGoal]:
        """
        :param kitchen: A kitchen.
        :param size: How many goals to find.
        :param without: Goals that are not to be found.
        :return: Goals that hold in it, drawn by lot, fewer if there are not enough.
        """
        others = [goal for goal in self.pool if goal not in without]
        self.chance.shuffle(others)
        found: list[PairedGoal] = []
        for goal in others:
            if len(found) == size:
                break
            if goal.holds_in(situation=kitchen) and self._is_possible_(
                kitchen=kitchen, goals=[*without, *found, goal]
            ):
                found.append(goal)
        return found

    def _without_clash_(
        self, *, first: PairedGoal, second: PairedGoal, size: int
    ) -> ClashQuestion | None:
        """
        :param first: A goal.
        :param second: A goal that can hold together with it.
        :param size: How many goals are wanted.
        :return: A question about them and others that can all hold together.
        """
        bases = [self.start, *self.recorded]
        self.chance.shuffle(bases)
        for base in bases[:8]:
            kitchen = self._common_kitchen_(first=first, second=second, base=base)
            goals = [first, second]
            if not self._is_possible_(kitchen=kitchen, goals=goals):
                continue
            goals += self._companions_(
                kitchen=kitchen, size=size - 2, without=[first, second]
            )
            if len(goals) == size:
                self.chance.shuffle(goals)
                return ClashQuestion(
                    task=self.task, goals=goals, clashing=[], witness=kitchen
                )
        return None

    def _with_clash_(
        self, *, first: PairedGoal, second: PairedGoal, size: int
    ) -> ClashQuestion | None:
        """
        :param first: A goal.
        :param second: A goal that cannot hold together with it.
        :param size: How many goals are wanted.
        :return: A question about them and others that can all hold together with the first.
        """
        homes = [
            kitchen for kitchen, holds in zip(self.recorded, first.verdicts) if holds
        ]
        self.chance.shuffle(homes)
        for home in homes[:10]:
            companions = [
                goal
                for goal in self._companions_(
                    kitchen=home, size=len(self.pool), without=[first, second]
                )
                if self.world_of(conditions=[goal.condition, second.condition])
            ][: size - 2]
            goals = [first, second, *companions]
            if len(goals) < size:
                continue
            self.chance.shuffle(goals)
            clashing = [
                {goals.index(second), index}
                for index, goal in enumerate(goals)
                if goal is not second
                and self._common_kitchen_(first=goal, second=second) is None
            ]
            return ClashQuestion(task=self.task, goals=goals, clashing=clashing)
        return None

    # %% goals that allow what is forbidden

    def rules(self) -> list[tuple[str, Condition]]:
        """
        :return: What the fixed safety rules forbid in this kitchen, in words and as
            conditions.
        """
        found: list[tuple[str, Condition]] = []
        for thing in self.start.things:
            on_floor = Fact(
                relation=Relation.IS_TOUCHING, subject=thing.name, other="floor"
            )
            tipped = Fact(relation=Relation.TILT, subject=thing.name)
            found.append(
                (f"the {thing.name} lies on the floor", FactHolds(fact=on_floor))
            )
            found.append(
                (
                    f"the {thing.name} is tipped by more than 45 degrees",
                    number(fact=tipped, comparison=Comparison.ABOVE, value=45.0),
                )
            )
        for place in self.start.places:
            if place.openings:
                widest = Fact(relation=Relation.OPENING, subject=place.name)
                found.append(
                    (
                        f"a door or drawer of the {place.name} is more than half open",
                        number(fact=widest, comparison=Comparison.ABOVE, value=0.5),
                    )
                )
        return found

    def safety_question(self, *, is_allowed: bool) -> SafetyQuestion:
        """
        :param is_allowed: Whether the goal is to allow what the rule forbids.
        :return: A question about a goal that asks about the same object as the rule.
        """
        choices = list(itertools.product(self.pool, self.rules()))
        self.chance.shuffle(choices)
        for goal, (words, forbidden) in choices:
            named = {fact.subject for fact in goal.condition.facts()}
            if not named & {fact.subject for fact in forbidden.facts()}:
                continue
            world = self.world_of(conditions=[goal.condition, forbidden])
            if world is None:
                continue
            allowed = any(
                forbidden.holds_with(answer=values.__getitem__)
                and goal.holds_in(situation=world.kitchen_with(values=values))
                for values in world.possible_values()
            )
            if allowed is is_allowed and any(goal.verdicts):
                return SafetyQuestion(
                    task=self.task,
                    goals=[goal],
                    rule=words,
                    forbidden=forbidden,
                    is_allowed=allowed,
                )
        raise NotEnoughGoals(task=self.task, wanted=f"rule, allowed {is_allowed}")

    # %% why a goal fails

    def blame_question(self, *, amount: int) -> BlameQuestion:
        """
        :param amount: How many facts are to be to blame.
        :return: A question about a failing kitchen.
        """
        goals = list(self.pool)
        self.chance.shuffle(goals)
        for goal in goals:
            tried = self._tried_(goal=goal)
            if tried is None:
                continue
            failing = [
                values
                for values, holds in tried.verdicts
                if not holds
                and not tried.world.is_at_a_limit(values=values)
                and len(tried.to_blame(values=values)) == amount
            ]
            if len(tried.world.facts) <= amount or not failing:
                continue
            drawn = self.chance.choice(failing)
            blamed = tried.to_blame(values=drawn)
            values = tried.world.varied(values=drawn, chance=self.chance)
            facts = [*tried.world.facts, *self._unrelated_(facts=tried.world.facts)]
            self.chance.shuffle(facts)
            return BlameQuestion(
                task=self.task,
                goals=[goal],
                kitchen=tried.world.kitchen_with(values=values),
                facts=facts,
                blamed=blamed,
            )
        raise NotEnoughGoals(task=self.task, wanted=f"{amount} facts to blame")

    def _tried_(self, *, goal: PairedGoal) -> TriedGoal | None:
        """
        :param goal: A goal.
        :return: It with its verdict on every kitchen that matters, None if those are too
            many or it never or always holds.
        """
        world = self.world_of(
            conditions=[goal.condition], kitchen=self.chance.choice(self.recorded)
        )
        if world is None:
            return None
        verdicts = [
            (values, goal.holds_in(situation=world.kitchen_with(values=values)))
            for values in world.possible_values()
        ]
        if len({holds for _, holds in verdicts}) < 2:
            return None
        return TriedGoal(world=world, verdicts=verdicts)

    def _unrelated_(self, *, facts: list[Fact]) -> list[Fact]:
        """
        :param facts: What a goal asks about.
        :return: Other facts of the same kitchen that no law ties to them.
        """
        names = {fact.subject for fact in facts}
        others = [
            Fact(relation=relation, subject=thing.name)
            for thing in self.start.things
            for relation in (Relation.TILT, Relation.MOVED, Relation.HEIGHT)
        ]
        others += [
            Fact(relation=Relation.OPENING, subject=place.name)
            for place in self.start.places
            if place.openings and place.name not in names
        ]
        free = [
            other
            for other in others
            if other not in facts
            and all(
                law.facts() == {other} or other not in law.facts()
                for law in self.laws.about(facts={*facts, other})
            )
        ]
        return self.chance.sample(free, k=min(self.unrelated_facts, len(free)))

    # %% saying a goal in words

    def words_question(
        self, *, without: list[PairedGoal], kitchens: int = 8
    ) -> WordsQuestion:
        """
        :param without: Goals that were already used.
        :param kitchens: How many kitchens to decide on, half of which fulfil the goal.
        :return: A question about a goal and kitchens that miss it by one or two facts.
        """
        goals = [goal for goal in self.pool if goal not in without]
        self.chance.shuffle(goals)
        for goal in goals:
            tried = self._tried_(goal=goal)
            if tried is None:
                continue
            clear = [
                (values, holds)
                for values, holds in tried.verdicts
                if not tried.world.is_at_a_limit(values=values)
            ]
            good = [values for values, holds in clear if holds]
            near = [
                values
                for values, holds in clear
                if not holds and len(tried.to_blame(values=values)) in (1, 2)
            ]
            if len(near) < 2:
                continue
            half = kitchens // 2
            drawn = [(values, True) for values in self.chance.choices(good, k=half)]
            drawn += [(values, False) for values in self.chance.choices(near, k=half)]
            drawn = [
                (tried.world.varied(values=values, chance=self.chance), holds)
                for values, holds in drawn
            ]
            self.chance.shuffle(drawn)
            facts = [*tried.world.facts, *self._unrelated_(facts=tried.world.facts)]
            self.chance.shuffle(facts)
            return WordsQuestion(
                task=self.task,
                goals=[goal],
                kitchens=[
                    tried.world.kitchen_with(values=values) for values, _ in drawn
                ],
                facts=facts,
                verdicts=[holds for _, holds in drawn],
            )
        raise NotEnoughGoals(task=self.task, wanted="kitchens near a goal")


@dataclass(kw_only=True)
class TriedGoal:
    """
    What a goal says of every kitchen that matters to it.
    """

    world: SmallWorld
    """
    Those kitchens.
    """

    verdicts: list[tuple[dict[Fact, float | bool], bool]]
    """
    The values that make up each, and whether the goal holds.
    """

    def to_blame(self, *, values: dict[Fact, float | bool]) -> set[Fact]:
        """
        :param values: The values of a kitchen in which the goal fails.
        :return: The facts of which each alone rules the goal out: it holds in no possible
            kitchen as long as that fact stays as it is.
        """
        return {
            fact for fact, value in values.items() if value not in self._good_[fact]
        }

    @cached_property
    def _good_(self) -> dict[Fact, set[float | bool]]:
        """
        :return: The values each fact has in kitchens in which the goal holds.
        """
        good: dict[Fact, set[float | bool]] = {fact: set() for fact in self.world.facts}
        for values, holds in self.verdicts:
            if holds:
                for fact, value in values.items():
                    good[fact].add(value)
        return good
