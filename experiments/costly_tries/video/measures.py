"""
Every number the video and the slides of costly tries show, counted from the saved
results.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from math import comb

import numpy as np
from actions import Repair
from case_tree import CaseTree
from cases import Source, Task
from experiment_videos.figures import EndingCounts, Lead
from experiment_videos.scene_choice import CaseEndings, Ending
from judge_checks import read_counted
from orders import Aim, Budget, Outcome
from tune import Tuning, reported_aims

from costly_tries.video.replay import CountedRuns
from costly_tries.video.words import MethodName

# %% counting


@dataclass(kw_only=True)
class Measures:
    """
    The numbers of costly tries.
    """

    runs: CountedRuns = field(default_factory=CountedRuns)
    """
    The counted runs.
    """

    draws: int = 10000
    """
    How often the cases are drawn again for a range.
    """

    @property
    def trees(self) -> list[CaseTree]:
        """
        :return: All counted cases.
        """
        return self.runs.scoreboard.trees

    @property
    def costs(self) -> list[float]:
        """
        :return: The seconds a wrong try can cost, from the smallest to the largest.
        """
        return sorted({aim.budget.cost_of_wrong_try for aim in reported_aims()})

    def find_outcomes(
        self, *, method: MethodName, cost: float | None = None
    ) -> list[Outcome]:
        """
        :param method: A method.
        :param cost: What a wrong try costs, None for one try left.
        :return: How all cases ended, with the orders tuned for solving.
        """
        aim = (
            self.runs.aim
            if cost is None
            else Aim(budget=Budget(cost_of_wrong_try=cost))
        )
        return self.runs.scoreboard.outcomes(method=method, aim=aim, trees=self.trees)

    def count_solved(self, *, method: MethodName, cost: float | None = None) -> int:
        """
        :param method: A method.
        :param cost: What a wrong try costs, None for one try left.
        :return: How many cases it solved.
        """
        return sum(item.solved for item in self.find_outcomes(method=method, cost=cost))

    def count_damaged(self, *, method: MethodName, cost: float | None = None) -> int:
        """
        :param method: A method.
        :param cost: What a wrong try costs, None for one try left.
        :return: In how many cases it broke something.
        """
        return sum(
            item.damaged for item in self.find_outcomes(method=method, cost=cost)
        )

    def count_tested_cases(self) -> int:
        """
        :return: In how many cases the testing robot ran a test with one try left.
        """
        return sum(
            item.tests > 0 for item in self.find_outcomes(method=MethodName.TESTS)
        )

    def count_endings(self, *, method: MethodName) -> EndingCounts:
        """
        :param method: A method.
        :return: How the cases ended with one try left.
        """
        solved = self.count_solved(method=method)
        damaged = self.count_damaged(method=method)
        return EndingCounts(
            method_words=method.words,
            solved=solved,
            damaged=damaged,
            left_open=len(self.trees) - solved - damaged,
            color=method.color,
        )

    def find_solved_range(
        self, *, method: MethodName, cost: float
    ) -> tuple[float, float]:
        """
        :param method: A method.
        :param cost: What a wrong try costs.
        :return: The 95 % range of the solved cases from drawing the cases again.
        """
        solved = np.array(
            [item.solved for item in self.find_outcomes(method=method, cost=cost)]
        )
        generator = np.random.default_rng(0)
        drawn = generator.integers(len(solved), size=(self.draws, len(solved)))
        low, high = np.percentile(solved[drawn].sum(axis=1), [2.5, 97.5])
        return float(low), float(high)

    # %% comparisons

    def find_lead(
        self,
        *,
        words: str,
        method: MethodName,
        rival: MethodName,
        only_told_sources: bool = False,
        price_of_damage: float = 0.0,
    ) -> Lead:
        """
        :param words: Who is compared, for the viewer.
        :param method: A method.
        :param rival: Another.
        :param only_told_sources: Whether to leave out causes no robot knew could happen.
        :param price_of_damage: How many solved cases a broken object counts, in tuning and here.
        :return: The lead with one try left.
        """
        trees = [
            tree
            for tree in self.trees
            if not only_told_sources or self.is_told(tree=tree)
        ]
        value: Callable[[Outcome], float] = lambda outcome: (
            outcome.solved - price_of_damage * outcome.damaged
        )
        points, low, high = self.runs.scoreboard.compare(
            method=method,
            rival=rival,
            aim=Aim(budget=self.runs.aim.budget, price_of_damage=price_of_damage),
            trees=trees,
            value=value,
        )
        return Lead(words=words, points=points, low=low, high=high, color=method.color)

    @staticmethod
    def is_told(*, tree: CaseTree) -> bool:
        """
        :param tree: A case.
        :return: Whether the robots knew that its causes can happen.
        """
        return set(tree.case.sources) <= set(Source.told(task=tree.case.task))

    @property
    def cases_ahead(self) -> tuple[int, int]:
        """
        :return: In how many cases with one try left only the told robot, and only the rule robot,
            solved the task.
        """
        told, rule = (
            [item.solved for item in self.find_outcomes(method=method)]
            for method in (MethodName.SOURCE_GIVEN, MethodName.SYMPTOM_ORDER)
        )
        pairs = list(zip(told, rule))
        return pairs.count((True, False)), pairs.count((False, True))

    @property
    def untold_cases_ahead(self) -> int:
        """
        :return: By how many cases the lead of the told robot comes from causes no robot knew.
        """
        lead = 0
        for tree, told, rule in zip(
            self.trees,
            self.find_outcomes(method=MethodName.SOURCE_GIVEN),
            self.find_outcomes(method=MethodName.SYMPTOM_ORDER),
        ):
            if not self.is_told(tree=tree):
                lead += told.solved - rule.solved
        return lead

    @property
    def chance_of_lead(self) -> float:
        """
        :return: How likely a split at least as uneven as :attr:`cases_ahead` is by chance.
        """
        ahead, behind = self.cases_ahead
        total = ahead + behind
        rarer = sum(comb(total, count) for count in range(min(ahead, behind) + 1))
        return min(1.0, 2 * rarer / 2**total)

    @property
    def corrected_chance(self) -> float:
        """
        :return: The same after correcting for all the costs looked at.
        """
        return min(1.0, self.chance_of_lead * len(self.costs))

    # %% what any single try can do

    @staticmethod
    def count_solvable(*, task: Task) -> int:
        """
        :param task: A task.
        :return: How many of its cases some set of repairs solves as the only try.
        """
        return sum(
            Ending.SOLVED in case.single_tries.values()
            for case in read_counted(task=task)
        )

    @staticmethod
    def count_solved_by_all_repairs(*, task: Task) -> int:
        """
        :param task: A task.
        :return: How many of its cases all repairs at once solve as the only try.
        """
        return sum(
            case.single_tries[
                max(case.single_tries, key=lambda label: label.count("+"))
            ]
            == Ending.SOLVED
            for case in read_counted(task=task)
        )

    @staticmethod
    def count_heavy_cups_solved_slowly() -> tuple[int, int]:
        """
        :return: How many cases with a much heavier cup some set of repairs with slow
            motions solves as the only try, and how many such cases there are.
        """
        heavy = [
            case
            for case in read_counted(task=Task.CUP)
            if Source.OVERFULL in case.sources
        ]
        solved = sum(
            any(
                ending == Ending.SOLVED
                for label, ending in case.single_tries.items()
                if Repair.MOVE_SLOWLY in label
            )
            for case in heavy
        )
        return solved, len(heavy)

    @staticmethod
    def count_practice_cases() -> int:
        """
        :return: On how many practice cases the rules were tuned, both tasks together.
        """
        return sum(len(Tuning(task=task).draw()[0].trees) for task in Task)

    @staticmethod
    def count_untold_practice_cases() -> int:
        """
        :return: On how many more practice cases, with causes no robot knew, only the told
            robot's rules were tuned.
        """
        return sum(len(Tuning(task=task).draw()[1].trees) for task in Task)

    # %% the lot

    def list_endings(self) -> list[CaseEndings]:
        """
        :return: How every counted case ended for the two methods the scenes are drawn by.
        """
        told, rule = (
            self.find_outcomes(method=method)
            for method in (MethodName.SOURCE_GIVEN, MethodName.SYMPTOM_ORDER)
        )
        return [
            CaseEndings(
                case_name=self.runs.name_tree(tree=tree),
                task_name=tree.case.task,
                ending_by_method={
                    MethodName.SOURCE_GIVEN: self.tell_ending(outcome=one),
                    MethodName.SYMPTOM_ORDER: self.tell_ending(outcome=other),
                },
            )
            for tree, one, other in zip(self.trees, told, rule)
        ]

    @staticmethod
    def tell_ending(*, outcome: Outcome) -> Ending:
        """
        :param outcome: How a case ended.
        :return: The same as an :class:`Ending`.
        """
        if outcome.solved:
            return Ending.SOLVED
        return Ending.DAMAGED if outcome.damaged else Ending.OPEN
