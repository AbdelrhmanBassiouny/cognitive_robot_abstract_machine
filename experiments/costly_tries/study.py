"""
Runs every method but the language model on a set of cases.

    python study.py check cup
    python study.py counted drawer
    python study.py counted cup 0.6    (all cups and handles at 0.6 of their strength)
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, replace
from enum import StrEnum
from multiprocessing import Pool
from pathlib import Path

from case_set import CaseSet, Composition
from case_tree import CaseTree
from cases import Task
from methods import TestingMethod
from tune import TunedTask, aim_name, reported_aims, results_folder

# %% the sets


class SetName(StrEnum):
    """
    The sets of cases the methods are run on.
    """

    CHECK = "check"
    COUNTED = "counted"

    @property
    def seed(self) -> int:
        """
        :return: The seed the set is drawn with.
        """
        return {SetName.CHECK: 2001, SetName.COUNTED: 3001}[self]

    @property
    def composition(self) -> Composition:
        """
        :return: How many cases of what it has, for each task.
        """
        return {
            SetName.CHECK: Composition(
                per_told_source=6, per_pair=1, per_untold_source=3
            ),
            SetName.COUNTED: Composition(
                per_told_source=10, per_pair=2, per_untold_source=8
            ),
        }[self]


# %% one run of the study


@dataclass(kw_only=True, frozen=True)
class Study:
    """
    A set of cases of one task that all methods work on.
    """

    set_name: SetName
    """
    Which set.
    """

    task: Task
    """
    The task.
    """

    strength: float = 1.0
    """
    What the strength of all cups and handles is multiplied with.
    """

    @property
    def name(self) -> str:
        """
        :return: The start of its file names.
        """
        suffix = "" if self.strength == 1.0 else f"_strength{self.strength:g}"
        return f"{self.set_name}{suffix}_{self.task}"

    @property
    def cases_path(self) -> Path:
        """
        :return: Where its cases and reports are saved.
        """
        return results_folder() / f"{self.name}.json.gz"

    @property
    def decisions_path(self) -> Path:
        """
        :return: Where is saved what each method did.
        """
        return results_folder() / f"{self.name}_decisions.json"

    def draw(self) -> CaseSet:
        """
        :return: The cases, each with its failed first try.
        """
        cases = CaseSet.draw(
            task=self.task,
            seed=self.set_name.seed,
            prefix=self.set_name[0],
            composition=self.set_name.composition,
            processes=4,
        )
        if self.strength != 1.0:
            changed = [
                CaseTree(
                    case=replace(
                        tree.case, damage_limit=tree.case.damage_limit * self.strength
                    )
                )
                for tree in cases.trees
            ]
            cases.trees = [tree for tree in changed if tree.is_recoverable_failure]
            cases.trees = [
                CaseTree(case=tree.case, reports=tree.reports) for tree in cases.trees
            ]
        return cases

    def run(self) -> None:
        """
        Draws the cases, lets every method work on each, and saves both.
        """
        cases = self.draw()
        decisions = {}
        with Pool(4) as pool:
            for tree, made in pool.imap_unordered(
                work_on_case, cases.trees, chunksize=1
            ):
                cases.find(identifier=tree.case.identifier).reports = tree.reports
                decisions[tree.case.identifier] = made
        cases.save(path=self.cases_path)
        self.decisions_path.write_text(
            json.dumps(dict(sorted(decisions.items())), indent=0)
        )
        print(self.name, len(cases.trees), "cases done", flush=True)


def work_on_case(
    tree: CaseTree,
) -> tuple[CaseTree, dict[str, dict[str, dict[str, list[str]]]]]:
    """
    :param tree: A case.
    :return: It with all reports, and by aim and method what the method did and which sources
        it named last.
    """
    tuned = TunedTask.load(task=tree.case.task)
    made = {}
    for aim in reported_aims():
        made[aim_name(aim=aim)] = {}
        for name, method in tuned.make_methods(aim=aim).items():
            labels = method.work(tree=tree, budget=aim.budget)
            named = (
                sorted(method.names_found.get(tree.case.identifier, ()))
                if isinstance(method, TestingMethod)
                else []
            )
            made[aim_name(aim=aim)][name] = {"actions": labels, "named": named}
    return CaseTree(case=tree.case, reports=tree.reports), made


if __name__ == "__main__":
    Study(
        set_name=SetName(sys.argv[1]),
        task=Task(sys.argv[2]),
        strength=float(sys.argv[3]) if len(sys.argv) > 3 else 1.0,
    ).run()
