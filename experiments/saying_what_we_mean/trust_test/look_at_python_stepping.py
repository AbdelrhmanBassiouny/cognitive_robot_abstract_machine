"""
Steps into running Python goals of the practice tasks in the same ways as
``look_at_engine.py`` steps into EQL.

python look_at_python_stepping.py ../second_check > python_stepping.json
"""

from __future__ import annotations

import ast
import json
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "second_check"), str(HERE.parent)]

from conditions import Fact  # noqa: E402
from prepare_questions import PracticeTask  # noqa: E402
from situation import Situation  # noqa: E402
from small_world import SmallWorld  # noqa: E402
from step_into_python import (  # noqa: E402
    RunWasStopped,
    SteppedRun,
    requirements_in,
)
from trust_questions import PairedGoal, QuestionMaker  # noqa: E402
from written import ExistingGoals  # noqa: E402
from written_goals import Language  # noqa: E402


@dataclass(kw_only=True)
class PythonSteppingCount:
    """
    How often stepping into a Python goal does what it should and nothing else.
    """

    maker: QuestionMaker
    """
    Gives the goals of a task and their kitchens.
    """

    outcomes: Counter = field(default_factory=Counter)
    """
    By kind of step and outcome, how many kitchens.
    """

    def add(self, *, goal: PairedGoal) -> None:
        """
        :param goal: A goal, which is tried on five kitchens.
        """
        chance = self.maker.chance
        world = self.maker.world_of(
            conditions=[goal.condition], kitchen=chance.choice(self.maker.recorded)
        )
        code = goal.texts[Language.PYTHON].code
        requirements = requirements_in(code=code)
        if world is None:
            return
        shape = "a plain and" if requirements else "another shape"
        self.outcomes[f"goals whose last line is {shape}"] += 1
        everything = list(world.possible_values())
        for values in chance.sample(everything, k=min(5, len(everything))):
            kitchen = world.kitchen_with(values=values)
            self._pretend_(goal=goal, world=world, values=values, kitchen=kitchen)
            if requirements:
                self._turn_(code=code, requirements=requirements, kitchen=kitchen)
                self._stop_(code=code, requirements=requirements, kitchen=kitchen)

    def _pretend_(
        self,
        *,
        goal: PairedGoal,
        world: SmallWorld,
        values: dict[Fact, float | bool],
        kitchen: Situation,
    ) -> None:
        """
        :param goal: A goal.
        :param world: The kitchens that matter to it.
        :param values: The facts of one of them.
        :param kitchen: That kitchen.
        """
        fact = self.maker.chance.choice(sorted(values))
        other = self.maker.chance.choice(world.values[fact])
        run = SteppedRun(
            code=goal.texts[Language.PYTHON].code,
            kitchen=kitchen,
            laws=self.maker.laws,
            pretended={fact: other},
        )
        changed = values | {fact: other}
        right = goal.condition.holds_with(answer=changed.__getitem__)
        self._note_(step="take one fact for something else", ok=run.verdict() is right)

    def _turn_(self, *, code: str, requirements: list[str], kitchen: Situation) -> None:
        """
        :param code: The code of a goal.
        :param requirements: Its requirements.
        :param kitchen: A kitchen.
        """
        position = self.maker.chance.randrange(len(requirements))
        run = SteppedRun(
            code=code, kitchen=kitchen, laws=self.maker.laws, turned=position
        )
        alone = [
            SteppedRun(
                code=only_with(code=code, requirement=requirement),
                kitchen=kitchen,
                laws=self.maker.laws,
            ).verdict()
            for requirement in requirements
        ]
        alone[position] = not alone[position]
        self._note_(
            step="replace a requirement during a run", ok=run.verdict() is all(alone)
        )

    def _stop_(self, *, code: str, requirements: list[str], kitchen: Situation) -> None:
        """
        :param code: The code of a goal.
        :param requirements: Its requirements.
        :param kitchen: A kitchen.
        """
        run = SteppedRun(
            code=code, kitchen=kitchen, laws=self.maker.laws, stop_before=1
        )
        try:
            run.verdict()
            ending = "ran to its end, since the first requirement failed"
        except RunWasStopped:
            ending = "stopped"
        first = SteppedRun(
            code=only_with(code=code, requirement=requirements[0]),
            kitchen=kitchen,
            laws=self.maker.laws,
        )
        first.verdict()
        clean = set(run.asked) <= {*first.asked}
        self._note_(step=f"stop before the second requirement: {ending}", ok=clean)

    def _note_(self, *, step: str, ok: bool) -> None:
        """
        :param step: What was done.
        :param ok: Whether it did what it should.
        """
        self.outcomes[f"{step}: {'right' if ok else 'wrong'}"] += 1


def only_with(*, code: str, requirement: str) -> str:
    """
    :param code: The code of a goal.
    :param requirement: One of its requirements.
    :return: The code of the goal with nothing but this requirement.
    """
    module = ast.parse(code)
    for statement in module.body:
        if isinstance(statement, ast.FunctionDef) and statement.name == "goal":
            statement.body[-1].value = ast.parse(requirement, mode="eval").body
    return ast.unparse(module)


def main() -> None:
    """
    Steps into every goal of the practice tasks that has a small world.
    """
    goals = ExistingGoals(folder=Path(sys.argv[1]))
    total: Counter = Counter()
    for task in PracticeTask:
        count = PythonSteppingCount(maker=QuestionMaker(goals=goals, task=task.value))
        for goal in count.maker.pool:
            count.add(goal=goal)
        total += count.outcomes
    print(json.dumps(dict(sorted(total.items())), indent=1))


if __name__ == "__main__":
    main()
