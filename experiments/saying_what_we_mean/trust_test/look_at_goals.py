"""
Counts, without asking a language model, how many of the existing goals can be read,
whether what was read decides every kitchen as the goal itself does, and what a solver
says of them.

python look_at_goals.py <solver program> > reading.json
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "second_check"), str(HERE.parent)]

from conditions import Condition, Opposite  # noqa: E402
from edited_kitchen import EditedKitchen  # noqa: E402
from laws import KitchenLaws  # noqa: E402
from small_world import SmallWorld  # noqa: E402
from solver import Solver  # noqa: E402
from ways import House  # noqa: E402
from written import ExistingGoal, ExistingGoals  # noqa: E402

# %% what can come out


class Outcome(StrEnum):
    """
    What became of one goal.
    """

    DOES_NOT_RUN = "does not run itself"
    NOT_READ = "runs, but cannot be read"
    READ_WRONGLY = "read, but decides a kitchen differently"
    READ_RIGHTLY = "read, and decides every kitchen the same"


class SolverOutcome(StrEnum):
    """
    What the solver said of one goal that was read.
    """

    CONFIRMED = "can hold, and the goal itself accepts the example kitchen"
    NOT_CONFIRMED = "can hold, but the goal itself refuses the example kitchen"
    IMPOSSIBLE = "can never hold"
    GAVE_UP = "no answer"


class SmallWorldOutcome(StrEnum):
    """
    Whether trying out every kitchen that matters says the same as the solver.
    """

    TOO_LARGE = "too many kitchens to try out, or not settled by trying"
    SAME = "the solver is right about the goal and about its opposite"
    DIFFERENT = "the solver is wrong"


@dataclass(kw_only=True)
class ReadingCount:
    """
    What became of the goals of one language.
    """

    command: tuple[str, ...]
    """
    The program that solves.
    """

    largest_world: int = 20000
    """
    How many kitchens are tried out at most for one goal.
    """

    outcomes: Counter = field(default_factory=Counter)
    """
    How many goals had each outcome.
    """

    reasons: Counter = field(default_factory=Counter)
    """
    How often each reason stood in the way.
    """

    solved: Counter = field(default_factory=Counter)
    """
    How many goals the solver said what of.
    """

    tried_out: Counter = field(default_factory=Counter)
    """
    How often trying out everything agreed.
    """

    impossible: list[str] = field(default_factory=list)
    """
    The goals that can never hold.
    """

    seconds_reading: float = 0.0
    """
    How long the reading took in all.
    """

    seconds_solving: float = 0.0
    """
    How long the solver took in all.
    """

    def add(self, *, goal: ExistingGoal, goals: ExistingGoals) -> None:
        """
        :param goal: A goal.
        :param goals: All goals, with the kitchens.
        """
        house = goals.house(task=goal.task)
        ends = [end.situation for end in house.end_states]
        try:
            verdicts = [goal.holds_in(situation=end) for end in ends]
        except Exception as reason:
            self._note_(outcome=Outcome.DOES_NOT_RUN, reason=reason)
            return
        begun = time.perf_counter()
        try:
            condition = goal.read(start=house.start)
        except Exception as reason:
            self._note_(outcome=Outcome.NOT_READ, reason=reason)
            return
        self.seconds_reading += time.perf_counter() - begun
        same = verdicts == [condition.holds_in(situation=end) for end in ends]
        self.outcomes[Outcome.READ_RIGHTLY if same else Outcome.READ_WRONGLY] += 1
        self._solve_(goal=goal, condition=condition, house=house)

    def _solve_(
        self, *, goal: ExistingGoal, condition: Condition, house: House
    ) -> None:
        """
        :param goal: A goal.
        :param condition: What was read from it.
        :param house: The kitchen it is about.
        """
        laws = KitchenLaws(start=house.start)
        solver = Solver(laws=laws, command=self.command)
        begun = time.perf_counter()
        verdict = solver.ask(conditions=[condition])
        self.seconds_solving += time.perf_counter() - begun
        if verdict.is_possible is None:
            self.solved[SolverOutcome.GAVE_UP] += 1
            return
        if verdict.is_possible:
            edited = EditedKitchen.copy_of(situation=house.end_states[0].situation)
            edited.set_all(values=verdict.example)
            accepted = goal.holds_in(situation=edited.situation)
            self.solved[
                SolverOutcome.CONFIRMED if accepted else SolverOutcome.NOT_CONFIRMED
            ] += 1
        else:
            self.solved[SolverOutcome.IMPOSSIBLE] += 1
            self.impossible.append(f"{goal.task} {goal.written_by} {goal.name}")
        world = SmallWorld(conditions=[condition], laws=laws, kitchen=house.start)
        if not world.is_complete or world.size > self.largest_world:
            self.tried_out[SmallWorldOutcome.TOO_LARGE] += 1
            return
        seen = {
            condition.holds_with(answer=values.__getitem__)
            for values in world.possible_values()
        }
        can_fail = solver.ask(conditions=[Opposite(condition=condition)]).is_possible
        agrees = (True in seen, False in seen) == (verdict.is_possible, can_fail)
        self.tried_out[
            SmallWorldOutcome.SAME if agrees else SmallWorldOutcome.DIFFERENT
        ] += 1

    def _note_(self, *, outcome: Outcome, reason: Exception) -> None:
        """
        :param outcome: What became of a goal.
        :param reason: What stood in the way.
        """
        self.outcomes[outcome] += 1
        first_line = str(reason).splitlines()[0]
        self.reasons[f"{outcome}: {type(reason).__name__}: {first_line}"] += 1


def main() -> None:
    """
    Reads every goal and writes the counts.
    """
    goals = ExistingGoals(folder=HERE.parent / "second_check")
    counts: dict[str, ReadingCount] = {}
    for goal in goals.goals:
        counts.setdefault(goal.language, ReadingCount(command=(sys.argv[1],))).add(
            goal=goal, goals=goals
        )
    print(
        json.dumps(
            {
                language: {
                    "goals": count.outcomes.total(),
                    "outcomes": dict(count.outcomes.most_common()),
                    "reasons": dict(count.reasons.most_common()),
                    "what the solver says": dict(count.solved.most_common()),
                    "goals that can never hold": count.impossible,
                    "everything tried out": dict(count.tried_out.most_common()),
                    "seconds to read": round(count.seconds_reading, 1),
                    "seconds to solve": round(count.seconds_solving, 1),
                }
                for language, count in counts.items()
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
