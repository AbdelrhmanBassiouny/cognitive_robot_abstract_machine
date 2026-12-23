"""
Counts what every method reached on a set of cases, from the saved files alone.

    python score.py check
    python score.py counted
    python score.py counted 0.6
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from case_set import CaseSet
from case_tree import CaseTree
from cases import Task
from methods import judge
from orders import Aim, Outcome
from study import SetName, Study
from tune import aim_name, reported_aims

# %% the saved results of both tasks


@dataclass(kw_only=True)
class Scoreboard:
    """
    The saved results of one set, both tasks together.
    """

    set_name: SetName
    """
    The set.
    """

    strength: float = 1.0
    """
    The factor on the strength of cups and handles.
    """

    trees: list[CaseTree] = field(init=False, default_factory=list)
    """
    All cases.
    """

    decisions: dict[str, dict[str, dict[str, dict[str, list[str]]]]] = field(
        init=False, default_factory=dict
    )
    """
    By case, aim and method, the actions done and the sources named.
    """

    def __post_init__(self) -> None:
        for task in Task:
            study = Study(set_name=self.set_name, task=task, strength=self.strength)
            self.trees += CaseSet.load(path=study.cases_path).trees
            self.decisions |= json.loads(study.decisions_path.read_text())
            answers = study.decisions_path.with_name(
                f"{study.name}_language_model.json"
            )
            if answers.exists():
                self.add_answers(answers=json.loads(answers.read_text()))

    def add_answers(
        self, *, answers: dict[str, dict[str, dict[str, dict[str, list[str]]]]]
    ) -> None:
        """
        Adds what the language model did, for the costs it was told of.

        :param answers: By aim, method and case, the actions done and the sources named.
        """
        for aim, methods in answers.items():
            for method, made in methods.items():
                for identifier, item in made.items():
                    self.decisions[identifier][aim][method] = item

    @property
    def methods(self) -> list[str]:
        """
        :return: The names of the methods.
        """
        return list(next(iter(next(iter(self.decisions.values())).values())))

    def has_worked(self, *, method: str, aim: Aim) -> bool:
        """
        :param method: The name of a method.
        :param aim: An aim.
        :return: Whether the method was run for it.
        """
        return method in next(iter(self.decisions.values()))[aim_name(aim=aim)]

    def outcomes(
        self, *, method: str, aim: Aim, trees: list[CaseTree]
    ) -> list[Outcome]:
        """
        :param method: The name of a method.
        :param aim: What it was tuned for, and the budget.
        :param trees: The cases.
        :return: How they ended.
        """
        return [
            judge(
                tree=tree,
                labels=self.decisions[tree.case.identifier][aim_name(aim=aim)][method][
                    "actions"
                ],
                budget=aim.budget,
            )
            for tree in trees
        ]

    # %% ranges

    def compare(
        self,
        *,
        method: str,
        rival: str,
        aim: Aim,
        trees: list[CaseTree],
        value: Callable[[Outcome], float],
    ) -> tuple[float, float, float]:
        """
        :param method: The name of a method.
        :param rival: The name of another.
        :param aim: What both were tuned for, and the budget.
        :param trees: The cases.
        :param value: What to compare.
        :return: By how many points the method has more of it, and the 95 % range from drawing
            the cases again 10000 times.
        """
        difference = np.array(
            [
                value(one) - value(other)
                for one, other in zip(
                    self.outcomes(method=method, aim=aim, trees=trees),
                    self.outcomes(method=rival, aim=aim, trees=trees),
                )
            ]
        )
        generator = np.random.default_rng(0)
        drawn = generator.integers(len(difference), size=(10000, len(difference)))
        low, high = np.percentile(difference[drawn].mean(axis=1), [2.5, 97.5])
        return tuple(float(100 * item) for item in (difference.mean(), low, high))

    # %% printing

    def print_tables(self, *, trees: list[CaseTree], title: str) -> None:
        """
        Prints, for each cost, how many cases each method solved and damaged.

        :param trees: The cases.
        :param title: What they are.
        """
        for price in (0.0, 1.0):
            print(
                f"\n## {title}, {len(trees)} cases, tuned with a broken object worth {price:g} tasks"
            )
            aims = [aim for aim in reported_aims() if aim.price_of_damage == price]
            costs = "".join(f"{aim.budget.cost_of_wrong_try / 60:>12g}" for aim in aims)
            print(f"{'minutes per wrong try':34}{costs}   (solved/damaged)")
            for method in self.methods:
                cells = ""
                for aim in aims:
                    if not self.has_worked(method=method, aim=aim):
                        cells += f"{'-':>12}"
                        continue
                    found = self.outcomes(method=method, aim=aim, trees=trees)
                    solved = sum(item.solved for item in found)
                    damaged = sum(item.damaged for item in found)
                    cells += f"{f'{solved}/{damaged}':>12}"
                print(f"{method:34}{cells}")

    def print_comparisons(
        self, *, method: str, trees: list[CaseTree], title: str
    ) -> None:
        """
        Prints a method against every other, in points of solved and of damaged cases.

        :param method: The method.
        :param trees: The cases.
        :param title: What they are.
        """
        for word, value in (
            ("solved", lambda outcome: outcome.solved),
            ("damaged", lambda outcome: outcome.damaged),
        ):
            print(
                f"\n### {title}: '{method}' minus rival, points of cases {word} [95 % range]"
            )
            for rival in self.methods:
                if rival == method:
                    continue
                cells = ""
                for aim in reported_aims():
                    if aim.price_of_damage:
                        continue
                    if not self.has_worked(method=rival, aim=aim):
                        cells += f"{'-':>15}"
                        continue
                    mean, low, high = self.compare(
                        method=method, rival=rival, aim=aim, trees=trees, value=value
                    )
                    cells += f"{f'{mean:.0f} [{low:.0f},{high:.0f}]':>15}"
                print(f"{rival:30}{cells}")


if __name__ == "__main__":
    board = Scoreboard(
        set_name=SetName(sys.argv[1]),
        strength=float(sys.argv[2]) if len(sys.argv) > 2 else 1.0,
    )
    board.print_tables(trees=board.trees, title="Both tasks")
    for task in Task:
        chosen = [tree for tree in board.trees if tree.case.task is task]
        board.print_tables(trees=chosen, title=str(task))
    for method in ("source given", "tests, then repair"):
        board.print_comparisons(method=method, trees=board.trees, title="Both tasks")
