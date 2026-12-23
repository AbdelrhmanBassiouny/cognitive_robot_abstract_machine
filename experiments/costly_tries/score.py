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
from cases import Source, Task
from methods import judge
from orders import Aim, Budget, Outcome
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
    By :meth:`name_case`, aim and method, the actions done and the sources named.
    """

    def __post_init__(self) -> None:
        for task in Task:
            study = Study(set_name=self.set_name, task=task, strength=self.strength)
            self.trees += CaseSet.load(path=study.cases_path).trees
            decisions = json.loads(study.decisions_path.read_text())
            for identifier, made in decisions.items():
                self.decisions[self.name_case(task=task, identifier=identifier)] = made
            answers = study.decisions_path.with_name(
                f"{study.name}_language_model.json"
            )
            if answers.exists():
                self.add_answers(task=task, answers=json.loads(answers.read_text()))

    @staticmethod
    def name_case(*, task: Task, identifier: str) -> str:
        """
        :param task: The task of a case.
        :param identifier: Its identifier, which may occur in the other task too.
        :return: A name no other case has.
        """
        return f"{task} {identifier}"

    def find_decision(
        self, *, tree: CaseTree, aim: Aim, method: str
    ) -> dict[str, list[str]]:
        """
        :param tree: A case.
        :param aim: What the method was tuned for.
        :param method: The name of a method.
        :return: The actions it did on the case and the sources it named.
        """
        name = self.name_case(task=tree.case.task, identifier=tree.case.identifier)
        return self.decisions[name][aim_name(aim=aim)][method]

    def add_answers(
        self,
        *,
        task: Task,
        answers: dict[str, dict[str, dict[str, dict[str, list[str]]]]],
    ) -> None:
        """
        Adds what the language model did, for the costs it was told of.

        :param task: The task it worked on.
        :param answers: By cost, method and case, the actions done and the sources named.
        """
        for aim in reported_aims():
            told = answers.get(f"{aim.budget.cost_of_wrong_try:.0f}", {})
            for method, made in told.items():
                for identifier, item in made.items():
                    name = self.name_case(task=task, identifier=identifier)
                    self.decisions[name][aim_name(aim=aim)][method] = item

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
                labels=self.find_decision(tree=tree, aim=aim, method=method)["actions"],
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
        Prints a method against every other.

        :param method: The method.
        :param trees: The cases.
        :param title: What they are.
        """
        for words, price, value in (
            ("solved", 0.0, lambda outcome: outcome.solved),
            ("damaged", 0.0, lambda outcome: outcome.damaged),
            (
                "solved minus damaged, tuned for that",
                1.0,
                lambda outcome: outcome.solved - outcome.damaged,
            ),
        ):
            print(
                f"\n### {title}: '{method}' minus rival, points of cases {words} [95 % range]"
            )
            for rival in self.methods:
                if rival == method:
                    continue
                cells = ""
                for aim in reported_aims():
                    if aim.price_of_damage != price:
                        continue
                    if not (
                        self.has_worked(method=rival, aim=aim)
                        and self.has_worked(method=method, aim=aim)
                    ):
                        cells += f"{'-':>19}"
                        continue
                    mean, low, high = self.compare(
                        method=method, rival=rival, aim=aim, trees=trees, value=value
                    )
                    cells += f"{f'{mean:.1f} [{low:.1f},{high:.1f}]':>19}"
                print(f"{rival:30}{cells}")

    def print_groups(self, *, aim: Aim) -> None:
        """
        Prints what every method reached on each kind of case.

        :param aim: What the methods were tuned for, and the budget.
        """
        groups = {
            "one told source": lambda case: (
                len(case.sources) == 1
                and case.sources[0] in Source.told(task=case.task)
            ),
            "two told sources": lambda case: len(case.sources) == 2,
            "an untold source": lambda case: (
                case.sources[0] in Source.untold(task=case.task)
            ),
            "not locked": lambda case: Source.LOCKED not in case.sources,
        } | {
            str(source): lambda case, source=source: case.sources == (source,)
            for source in Source
        }
        print(f"\n## By kind of case, {aim_name(aim=aim)} (solved/damaged)")
        methods = [
            name for name in self.methods if self.has_worked(method=name, aim=aim)
        ]
        print(f"{'':24}{'cases':>6}  " + "  ".join(methods))
        for title, belongs in groups.items():
            trees = [tree for tree in self.trees if belongs(tree.case)]
            cells = ""
            for method in methods:
                found = self.outcomes(method=method, aim=aim, trees=trees)
                solved = sum(item.solved for item in found)
                damaged = sum(item.damaged for item in found)
                cells += "  " + f"{solved}/{damaged}".rjust(len(method))
            print(f"{title:24}{len(trees):>6}{cells}")

    def print_effort(self, *, aim: Aim) -> None:
        """
        Prints tests, tries and robot time per case, damage done by tests, and how often the
        named sources were exactly the true ones.

        :param aim: What the methods were tuned for, and the budget.
        """
        print(f"\n## Effort, {aim_name(aim=aim)}")
        print(
            f"{'':34}{'tests':>7}{'tries':>7}{'minutes':>9}{'damaged in tests':>18}{'named right':>13}"
        )
        for method in self.methods:
            if not self.has_worked(method=method, aim=aim):
                continue
            found = self.outcomes(method=method, aim=aim, trees=self.trees)
            tests = np.mean([item.tests for item in found])
            tries = np.mean([item.tries for item in found])
            minutes = np.mean([item.seconds for item in found]) / 60
            in_tests = named = 0
            for tree, outcome in zip(self.trees, found):
                made = self.find_decision(tree=tree, aim=aim, method=method)
                last = made["actions"][outcome.tests + outcome.tries - 1 :][:1]
                in_tests += outcome.damaged and last[0].startswith("test:")
                named += set(made["named"]) == set(tree.case.sources)
            print(
                f"{method:34}{tests:7.2f}{tries:7.2f}{minutes:9.1f}{in_tests:18}{named:13}"
            )


if __name__ == "__main__":
    board = Scoreboard(
        set_name=SetName(sys.argv[1]),
        strength=float(sys.argv[2]) if len(sys.argv) > 2 else 1.0,
    )
    board.print_tables(trees=board.trees, title="Both tasks")
    for task in Task:
        chosen = [tree for tree in board.trees if tree.case.task is task]
        board.print_tables(trees=chosen, title=str(task))
    for method in board.methods:
        if method not in ("repeat", "careful first", "fixed order", "order by symptom"):
            board.print_comparisons(
                method=method, trees=board.trees, title="Both tasks"
            )
    for cost in (0.0, 600.0):
        aim = Aim(budget=Budget(cost_of_wrong_try=cost))
        board.print_groups(aim=aim)
        board.print_effort(aim=aim)
