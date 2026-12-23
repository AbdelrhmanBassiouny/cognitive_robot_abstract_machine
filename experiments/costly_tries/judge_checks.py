"""
Recomputes what an independent judge added after the study. All of it was done after the
results were known, so it only explains.

    python judge_checks.py simulate    (every set of repairs as the one try left, some minutes)
    python judge_checks.py
"""

from __future__ import annotations

import gzip
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from math import comb
from multiprocessing import Pool
from pathlib import Path

import numpy

from actions import Action
from case_set import CaseSet
from case_tree import CaseTree
from cases import Task
from recount import judge_actions

# %% what is read


@dataclass(kw_only=True)
class CountedCase:
    """
    One counted case with what every method and every single try leads to.
    """

    sources: list[str]
    """
    The true sources.
    """

    symptom: str
    """
    How the first try ended.
    """

    endings: dict[tuple[str, str, str], str]
    """
    How the case ended, by cost of a wrong try, price of damage and method.
    """

    single_tries: dict[str, str]
    """
    How the case ends with one try, by the label of its repairs.
    """

    @property
    def is_told(self) -> bool:
        """
        :return: Whether the robot knew that all its sources can happen.
        """
        untold = {"mirrored", "overfull", "stool_in_the_way", "closes_itself"}
        return not untold.intersection(self.sources)


def results_path(*, name: str) -> Path:
    """
    :param name: The name of a file with results.
    :return: Where it is.
    """
    return Path(__file__).parent / "results" / name


def ending_of_try(*, solved: bool, damaged: bool, seconds: float) -> str:
    """
    :param solved: Whether the try solved the task.
    :param damaged: Whether it did damage.
    :param seconds: How long it took.
    :return: How a case with this as its only try ends.
    """
    if damaged:
        return "damaged"
    return "solved" if solved and seconds <= 600 else "open"


def read_counted(*, task: Task) -> list[CountedCase]:
    """
    :param task: The task.
    :return: Its counted cases.
    """
    with gzip.open(results_path(name=f"counted_{task}.json.gz")) as file:
        cases = json.load(file)["cases"]
    decisions = json.loads(
        results_path(name=f"counted_{task}_decisions.json").read_text()
    )
    single_tries = json.loads(results_path(name=f"every_try_{task}.json").read_text())
    read = []
    for case in cases:
        identifier = case["case"]["identifier"]
        reports = {tuple(item["sequence"]): item for item in case["reports"]}
        endings = {}
        for aim, methods in decisions[identifier].items():
            cost, price = aim.removeprefix("cost").split("_price")
            for method, made in methods.items():
                endings[cost, price, method] = judge_actions(
                    reports=reports, actions=made["actions"], cost=float(cost)
                )
        read.append(
            CountedCase(
                sources=[problem["source"] for problem in case["case"]["problems"]],
                symptom=reports[("try:",)]["symptom"],
                endings=endings,
                single_tries=single_tries[identifier],
            )
        )
    return read


# %% every single try


def simulate_every_try(tree: CaseTree) -> tuple[str, dict[str, str]]:
    """
    :param tree: A case.
    :return: Its identifier and how it ends with each set of repairs as its only try.
    """
    fresh = CaseTree(case=tree.case)
    endings = {}
    for action in Action.all_tries(task=tree.case.task):
        report = fresh.look_up(sequence=(*fresh.first, action.label))
        endings[action.label] = ending_of_try(
            solved=report.solved, damaged=report.damaged, seconds=report.seconds
        )
    return tree.case.identifier, endings


def simulate(*, task: Task) -> None:
    """
    Saves how every counted case ends with each set of repairs as its only try.

    :param task: The task.
    """
    trees = CaseSet.load(path=results_path(name=f"counted_{task}.json.gz")).trees
    with Pool(4) as pool:
        endings = dict(pool.imap_unordered(simulate_every_try, trees, chunksize=1))
    results_path(name=f"every_try_{task}.json").write_text(
        json.dumps(dict(sorted(endings.items())), indent=0)
    )


def tune_by_symptom(*, task: Task, weight: float) -> defaultdict[str, str]:
    """
    :param task: The task.
    :param weight: How many solved tasks a damaged object is worth.
    :return: For every symptom, the single try that does best on its tuning cases; for one
        they do not have, the single try that does best on all of them.
    """
    worth = {"solved": 1.0, "damaged": -weight, "open": 0.0}
    labels = [action.label for action in Action.all_tries(task=task)]
    overall = dict.fromkeys(labels, 0.0)
    totals: dict[str, dict[str, float]] = {}
    with gzip.open(results_path(name=f"tuning_{task}.json.gz")) as file:
        cases = json.load(file)["cases"]
    for case in cases:
        reports = {tuple(item["sequence"]): item for item in case["reports"]}
        sums = totals.setdefault(
            reports[("try:",)]["symptom"], dict.fromkeys(labels, 0.0)
        )
        for label in labels:
            report = reports[("try:", label)]
            ending = ending_of_try(
                solved=report["solved"],
                damaged=report["damaged"],
                seconds=report["seconds"],
            )
            sums[label] += worth[ending]
            overall[label] += worth[ending]
    best = {
        symptom: max(labels, key=lambda label: (sums[label], overall[label]))
        for symptom, sums in totals.items()
    }
    return defaultdict(lambda: max(labels, key=overall.get), best)


# %% printing


def tell_counts(*, endings: list[str]) -> str:
    """
    :param endings: How cases ended.
    :return: Solved and damaged, as text.
    """
    return f"{endings.count('solved')} / {endings.count('damaged')}"


def tell_range(*, differences: numpy.ndarray) -> str:
    """
    :param differences: One difference per case.
    :return: Their mean in points with its 95 % range, as text.
    """
    generator = numpy.random.default_rng(1)
    draws = generator.choice(differences, (10000, differences.size)).mean(axis=1) * 100
    low, high = numpy.percentile(draws, (2.5, 97.5))
    return f"{differences.mean() * 100:.1f} [{low:.1f},{high:.1f}]"


def print_single_tries(*, counted: dict[Task, list[CountedCase]]) -> None:
    """
    Prints how far one try can get without any source.

    :param counted: The counted cases by task.
    """
    print("One try left, solved / damaged")
    for task, cases in counted.items():
        labels = [action.label for action in Action.all_tries(task=task)]
        everything = max(labels, key=lambda label: label.count("+"))
        best = max(
            labels,
            key=lambda label: sum(
                case.single_tries[label] == "solved" for case in cases
            ),
        )
        solvable = sum("solved" in case.single_tries.values() for case in cases)
        print(f"  {task}: solvable by some set of repairs {solvable} of {len(cases)}")
        for name, label in (("all repairs", everything), ("best one set", best)):
            endings = [case.single_tries[label] for case in cases]
            print(f"    {name:14}{tell_counts(endings=endings):10} {label}")
        for name, is_forceful in (("without", False), ("with", True)):
            damaged = [
                sum(case.single_tries[label] == "damaged" for case in cases)
                for label in labels
                if ("squeeze_harder" in label or "pull_harder" in label) == is_forceful
            ]
            print(f"    damaged by sets {name} force: {numpy.mean(damaged):.1f} on average")
    for weight in (0.0, 0.5, 1.0):
        endings = []
        for task, cases in counted.items():
            tuned = tune_by_symptom(task=task, weight=weight)
            endings += [case.single_tries[tuned[case.symptom]] for case in cases]
        print(
            f"  one try by symptom, damage worth {weight}: {tell_counts(endings=endings)}"
        )


def print_lead(*, cases: list[CountedCase]) -> None:
    """
    Prints how firm the lead of *source given* with one try left is.

    :param cases: All counted cases.
    """
    print("\nOne try left, source given minus rival, solved")
    for rival in ("careful first", "fixed order", "order by symptom"):
        pairs = [
            tuple(
                case.endings["600", "0", method] == "solved"
                for method in ("source given", rival)
            )
            for case in cases
        ]
        ahead, behind = pairs.count((True, False)), pairs.count((False, True))
        count = ahead + behind
        chance = 2 * sum(comb(count, item) for item in range(behind + 1)) / 2**count
        told = numpy.array(
            [
                float(first) - float(second)
                for case, (first, second) in zip(cases, pairs)
                if case.is_told
            ]
        )
        print(
            f"  {rival:18}ahead in {ahead}, behind in {behind}, exact p {chance:.2g}, "
            f"told sources only ({told.size}): {tell_range(differences=told)}"
        )


def print_cross_choice(*, cases: list[CountedCase]) -> None:
    """
    Prints solved minus damaged with the tuning chosen on one half of the cases and counted on
    the other, averaged over 1000 ways to halve them.

    :param cases: All counted cases.
    """
    worth = {"solved": 1, "damaged": -1, "open": 0}
    generator = numpy.random.default_rng(1)
    halves = [
        numpy.array_split(generator.permutation(len(cases)), 2) for _ in range(1000)
    ]
    counted = {}
    for method in ("source given", "careful first", "fixed order", "order by symptom"):
        values = numpy.array(
            [
                [worth[case.endings["600", price, method]] for case in cases]
                for price in ("0", "1")
            ]
        )
        total = numpy.zeros(len(cases))
        for first, second in halves:
            for chosen_on, counted_on in ((first, second), (second, first)):
                better = values[:, chosen_on].sum(axis=1).argmax()
                total[counted_on] += values[better, counted_on]
        counted[method] = total / len(halves)
    print("\nOne try left, solved minus damaged, tuning chosen on the other half")
    for rival in ("careful first", "fixed order", "order by symptom"):
        difference = counted["source given"] - counted[rival]
        print(f"  source given minus {rival:18}{tell_range(differences=difference)}")


if __name__ == "__main__":
    if sys.argv[1:] == ["simulate"]:
        for one_task in Task:
            simulate(task=one_task)
    all_counted = {one_task: read_counted(task=one_task) for one_task in Task}
    print_single_tries(counted=all_counted)
    joined = [case for cases in all_counted.values() for case in cases]
    print_lead(cases=joined)
    print_cross_choice(cases=joined)
