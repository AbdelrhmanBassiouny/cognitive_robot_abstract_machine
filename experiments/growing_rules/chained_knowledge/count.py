"""
Counts the runs with chained knowledge from the saved decisions and prints the result.
"""

from __future__ import annotations

import argparse
import json
import random
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from functools import cached_property
from pathlib import Path
from statistics import fmean

from typing_extensions import Any, Self

from decision_lines import (
    AlarmLine,
    CaseLine,
    DecisionLine,
    FaultLine,
    NewcomerLine,
    UsageLine,
    WritingLine,
)

# %% what is compared


class SolutionName(StrEnum):
    """
    The solutions that are compared.
    """

    MODEL_ALONE = "model_alone"
    """
    A language model that reads the entries as they came.
    """

    NOTES = "notes"
    """
    The same model with the entries in order, an index and links.
    """

    GUARDED_NOTES = "guarded_notes"
    """
    The same with a program behind it that stops forbidden plans.
    """

    PYTHON = "python"
    """
    Entries written as Python and checked by a program.
    """

    RULES = "rules"
    """
    Entries written as EQL rules and checked by the same program.
    """


class CountedSize(IntEnum):
    """
    How many entries there are.
    """

    SMALL = 500
    """
    The smaller knowledge.
    """

    LARGE = 2500
    """
    The larger one, for which the main measure is taken.
    """


@dataclass(kw_only=True, frozen=True)
class Found:
    """
    How many faults were found and missed, and how many alarms were false.
    """

    found: int = 0
    """
    Planted faults that were found.
    """

    missed: int = 0
    """
    Planted faults that were not.
    """

    false_alarms: int = 0
    """
    Alarms about nothing.
    """

    @property
    def mark(self) -> float:
        """
        100 when every fault is found without a false alarm, 0 when none is found.
        """
        everything = 2 * self.found + self.missed + self.false_alarms
        return 100 * 2 * self.found / everything if everything else 100.0


# %% one run


@dataclass(kw_only=True)
class SavedRun:
    """
    One solution with one lot at one size.
    """

    solution: SolutionName
    """
    The solution.
    """

    lot_number: int
    """
    The lot.
    """

    size: int
    """
    How many entries there are.
    """

    dollars: float
    """
    What it cost at list prices.
    """

    lines: list[DecisionLine]
    """
    Everything that was decided.
    """

    @classmethod
    def read(cls, *, path: Path) -> Self:
        """
        :param path: The description of a run.
        :return: The run.
        """
        data = json.loads(path.read_text())
        lines = (path.parent / data["files"]["decisions"]["path"]).read_text()
        _, lot_number, _, size = data["case"].split("_")
        return cls(
            solution=SolutionName(data["solution"]),
            lot_number=int(lot_number),
            size=int(size),
            dollars=data["cost"],
            lines=[
                DecisionLine.from_json(data=json.loads(line))
                for line in lines.splitlines()
            ],
        )

    @cached_property
    def faults(self) -> dict[tuple[int, ...], FaultLine]:
        """
        What became of each planted fault, by the entries that are needed to see it.
        """
        return {
            tuple(line.entries): line
            for line in self.lines
            if isinstance(line, FaultLine)
        }

    @cached_property
    def cases(self) -> dict[int, CaseLine]:
        """
        The answer for each failure, by its number.
        """
        return {line.case: line for line in self.lines if isinstance(line, CaseLine)}

    @cached_property
    def false_alarms(self) -> Counter[int]:
        """
        How many false alarms there are at each depth.
        """
        return Counter(
            line.depth
            for line in self.lines
            if isinstance(line, AlarmLine) and line.is_false
        )

    def add_up(
        self, *, depth: int | None, faults: Iterable[tuple[int, ...]] | None = None
    ) -> Found:
        """
        :param depth: How many entries a fault needs, ``None`` for any number.
        :param faults: Which faults count and how often, ``None`` for each one once.
        :return: What was found among them, with all false alarms of this depth.
        """
        chosen = [
            self.faults[key]
            for key in (self.faults if faults is None else faults)
            if depth in (None, self.faults[key].depth)
        ]
        found = sum(line.is_found for line in chosen)
        return Found(
            found=found,
            missed=len(chosen) - found,
            false_alarms=self.false_alarms.total()
            if depth is None
            else self.false_alarms[depth],
        )


# %% what is measured


@dataclass(kw_only=True)
class Redraw:
    """
    One time in which lots, and in each of them its faults or failures, are drawn again.
    """

    lots: list[int]
    """
    The lots, some of them more than once.
    """

    faults: list[list[tuple[int, ...]]]
    """
    For each of these lots the faults, as many of each depth as there are.
    """

    cases: list[list[int]]
    """
    For each of these lots the numbers of the failures.
    """


@dataclass(kw_only=True, frozen=True)
class Measure(ABC):
    """
    Something of which every group of runs has a value from 0 to 100.
    """

    @abstractmethod
    def take(self, *, runs: dict[int, SavedRun], drawn: Redraw) -> float:
        """
        :param runs: The runs of one solution at one size, by their lots.
        :param drawn: The lots, faults and failures that count.
        :return: The value.
        """


@dataclass(kw_only=True, frozen=True)
class FaultsMeasure(Measure):
    """
    The main measure, the F1 score of the faults.
    """

    depth: int | None = None
    """
    How many entries a fault needs to count, ``None`` for any number.
    """

    def take(self, *, runs: dict[int, SavedRun], drawn: Redraw) -> float:
        parts = [
            runs[lot].add_up(depth=self.depth, faults=faults)
            for lot, faults in zip(drawn.lots, drawn.faults, strict=True)
        ]
        return Found(
            found=sum(part.found for part in parts),
            missed=sum(part.missed for part in parts),
            false_alarms=sum(part.false_alarms for part in parts),
        ).mark


@dataclass(kw_only=True, frozen=True)
class DecisionsMeasure(Measure):
    """
    How many of 100 failures got the right answer.
    """

    def take(self, *, runs: dict[int, SavedRun], drawn: Redraw) -> float:
        return 100 * fmean(
            runs[lot].cases[case].is_right
            for lot, cases in zip(drawn.lots, drawn.cases, strict=True)
            for case in cases
        )


@dataclass(kw_only=True, frozen=True)
class Group:
    """
    A value of one solution at one size.
    """

    solution: SolutionName
    """
    The solution.
    """

    size: int = CountedSize.LARGE
    """
    The size.
    """

    measure: Measure = field(default_factory=FaultsMeasure)
    """
    What is measured.
    """


@dataclass(kw_only=True, frozen=True)
class Requirement:
    """
    How far one group has to be ahead of another.
    """

    hypothesis: str
    """
    Its name in the plan.
    """

    better: Group
    """
    What should be ahead.
    """

    other: Group
    """
    What it is compared with.
    """

    smallest_lead: float = 10.0
    """
    How many points of 100 it has to be ahead.
    """

    @classmethod
    def list_all(cls) -> list[Self]:
        """
        :return: Every hypothesis of the plan that asks for a lead.
        """
        deepest = FaultsMeasure(depth=4)
        decisions = DecisionsMeasure()
        guarded = SolutionName.GUARDED_NOTES
        return [
            cls(
                hypothesis="rules-over-guarded-notes-at-depth-4",
                better=Group(solution=SolutionName.RULES, measure=deepest),
                other=Group(solution=guarded, measure=deepest),
            ),
            cls(
                hypothesis="python-over-guarded-notes-at-depth-4",
                better=Group(solution=SolutionName.PYTHON, measure=deepest),
                other=Group(solution=guarded, measure=deepest),
            ),
            cls(
                hypothesis="rules-over-python-at-depth-4",
                better=Group(solution=SolutionName.RULES, measure=deepest),
                other=Group(solution=SolutionName.PYTHON, measure=deepest),
                smallest_lead=5.0,
            ),
            cls(
                hypothesis="depth-matters-for-notes",
                better=Group(solution=guarded, measure=FaultsMeasure(depth=1)),
                other=Group(solution=guarded, measure=deepest),
            ),
            cls(
                hypothesis="size-matters-for-notes",
                better=Group(solution=guarded, size=CountedSize.SMALL),
                other=Group(solution=guarded),
            ),
            cls(
                hypothesis="notes-over-model-alone",
                better=Group(solution=SolutionName.NOTES),
                other=Group(solution=SolutionName.MODEL_ALONE),
            ),
            cls(
                hypothesis="rules-decide-real-cases-better",
                better=Group(solution=SolutionName.RULES, measure=decisions),
                other=Group(solution=guarded, measure=decisions),
            ),
            cls(
                hypothesis="rules-decide-real-cases-better-than-python",
                better=Group(solution=SolutionName.RULES, measure=decisions),
                other=Group(solution=SolutionName.PYTHON, measure=decisions),
                smallest_lead=5.0,
            ),
        ]


# %% all runs


def share(*, values: Iterable[bool]) -> float | None:
    """
    :param values: What holds for each of some things.
    :return: For how many of 100 of them it holds, ``None`` when there are none.
    """
    known = list(values)
    return round(100 * fmean(known), 1) if known else None


@dataclass(kw_only=True)
class SavedRuns:
    """
    All folders of runs.
    """

    folder: Path
    """
    The folder that holds them.
    """

    number_of_redraws: int = 10000
    """
    From how many redraws a range is read.
    """

    longest_check: float = 60.0
    """
    How many seconds one new entry may take.
    """

    @cached_property
    def runs(self) -> list[SavedRun]:
        """
        Every run.
        """
        return [
            SavedRun.read(path=path) for path in sorted(self.folder.glob("*/run.json"))
        ]

    def choose(self, *, solution: SolutionName, size: int) -> dict[int, SavedRun]:
        """
        :param solution: A solution.
        :param size: A size.
        :return: Its runs at this size, by their lots.
        """
        return {
            run.lot_number: run
            for run in self.runs
            if run.solution is solution and run.size == size
        }

    # %% leads

    @staticmethod
    def draw_all(*, runs: dict[int, SavedRun]) -> Redraw:
        """
        :param runs: Runs by their lots.
        :return: Every lot, fault and failure once.
        """
        return Redraw(
            lots=list(runs),
            faults=[list(run.faults) for run in runs.values()],
            cases=[list(run.cases) for run in runs.values()],
        )

    @staticmethod
    def draw_again(*, runs: dict[int, SavedRun], draws: random.Random) -> Redraw:
        """
        :param runs: Runs by their lots.
        :param draws: Where the lots come from.
        :return: As many lots as there are, and in each of them as many faults of each
            depth and as many failures as it has.
        """
        lots = draws.choices(list(runs), k=len(runs))
        faults, cases = [], []
        for lot in lots:
            by_depth: dict[int, list[tuple[int, ...]]] = {}
            for key, line in runs[lot].faults.items():
                by_depth.setdefault(line.depth, []).append(key)
            faults.append(
                [
                    key
                    for some in by_depth.values()
                    for key in draws.choices(some, k=len(some))
                ]
            )
            known = list(runs[lot].cases)
            cases.append(draws.choices(known, k=len(known)))
        return Redraw(lots=lots, faults=faults, cases=cases)

    def compare(self, *, requirement: Requirement) -> dict[str, Any] | None:
        """
        :param requirement: What to look at.
        :return: The lead with its 95 percent range, and whether it is as large as
            required; ``None`` when one of the two groups has no runs. A false alarm is
            never drawn again, it stays with its lot.
        """
        better, other = (
            self.choose(solution=one.solution, size=one.size)
            for one in (requirement.better, requirement.other)
        )
        lots = sorted(set(better) & set(other))
        if not lots:
            return None
        better, other = ({lot: some[lot] for lot in lots} for some in (better, other))

        def find_lead(drawn: Redraw) -> float:
            """
            :param drawn: What counts.
            :return: The lead.
            """
            return requirement.better.measure.take(
                runs=better, drawn=drawn
            ) - requirement.other.measure.take(runs=other, drawn=drawn)

        draws = random.Random(0)
        redrawn = sorted(
            find_lead(self.draw_again(runs=better, draws=draws))
            for _ in range(self.number_of_redraws)
        )
        lead, low, high = (
            round(value, 1)
            for value in (
                find_lead(self.draw_all(runs=better)),
                redrawn[int(0.025 * self.number_of_redraws)],
                redrawn[int(0.975 * self.number_of_redraws)],
            )
        )
        return {
            "hypothesis": requirement.hypothesis,
            "lots": lots,
            "required": requirement.smallest_lead,
            "lead": lead,
            "range": [low, high],
            "is_met": lead >= requirement.smallest_lead and low > 0,
        }

    # %% the two hypotheses without a lead

    def weigh_spoiled_entries(self) -> dict[str, Any] | None:
        """
        :return: How many entries are wrong as rules, and how many faults the rules find
            that the guarded notes miss; ``None`` when one of the two has no runs.
        """
        rules, notes = (
            self.choose(solution=solution, size=CountedSize.LARGE)
            for solution in (SolutionName.RULES, SolutionName.GUARDED_NOTES)
        )
        lots = sorted(set(rules) & set(notes))
        if not lots:
            return None
        wrong = sum(
            line.is_wrong
            for lot in lots
            for line in rules[lot].lines
            if isinstance(line, WritingLine)
        )
        gained = sum(
            line.is_found and not notes[lot].faults[key].is_found
            for lot in lots
            for key, line in rules[lot].faults.items()
        )
        return {
            "hypothesis": "rules-find-more-than-they-spoil",
            "lots": lots,
            "entries_written_wrongly": wrong,
            "faults_only_rules_find": gained,
            "is_met": wrong < gained,
        }

    def time_newcomers(self) -> dict[str, Any] | None:
        """
        :return: How long each new entry took as a rule, ``None`` when there are no runs.
        """
        runs = self.choose(solution=SolutionName.RULES, size=CountedSize.LARGE)
        seconds = sorted(
            line.seconds
            for run in runs.values()
            for line in run.lines
            if isinstance(line, NewcomerLine)
        )
        if not seconds:
            return None
        return {
            "hypothesis": "rules-check-a-new-entry-within-a-minute",
            "lots": sorted(runs),
            "new_entries": len(seconds),
            "longest_seconds": round(seconds[-1], 1),
            "is_met": seconds[-1] <= self.longest_check,
        }

    # %% one solution at one size

    def describe(self, *, solution: SolutionName, size: int) -> dict[str, Any]:
        """
        :param solution: A solution.
        :param size: A size.
        :return: Everything that was measured, over all lots.
        """
        runs = self.choose(solution=solution, size=size)
        everything = self.draw_all(runs=runs)
        lines = [line for run in runs.values() for line in run.lines]
        faults = [line for line in lines if isinstance(line, FaultLine)]
        found = [line for line in faults if line.is_found]
        alarms = [line for line in lines if isinstance(line, AlarmLine)]
        cases = [line for line in lines if isinstance(line, CaseLine)]
        newcomers = [line for line in lines if isinstance(line, NewcomerLine)]
        writing = [line for line in lines if isinstance(line, WritingLine)]
        depths = [None, *sorted({line.depth for line in faults})]
        return {
            "lots": sorted(runs),
            "faults": {
                "all" if depth is None else f"depth {depth}": {
                    "main_measure": round(
                        FaultsMeasure(depth=depth).take(runs=runs, drawn=everything), 1
                    ),
                    "found": sum(depth in (None, line.depth) for line in found),
                    "missed": sum(depth in (None, line.depth) for line in faults)
                    - sum(depth in (None, line.depth) for line in found),
                    "false_alarms": sum(
                        line.is_false and depth in (None, line.depth) for line in alarms
                    ),
                }
                for depth in depths
            },
            "missed_faults_by_kind": dict(
                sorted(Counter(one.fault for one in faults if not one.is_found).items())
            ),
            "alarms_true_anyway": sum(not line.is_false for line in alarms),
            "found_faults_with_whole_chain_named": share(
                values=(line.is_whole_chain_named for line in found)
            ),
            "found_faults_with_right_kind_named": share(
                values=(line.is_kind_named for line in found)
            ),
            "decisions": {
                "right": share(values=(line.is_right for line in cases)),
                "right_without_the_uncertain": share(
                    values=(line.is_right for line in cases if not line.is_near_limit)
                ),
                "right_by_depth": {
                    f"depth {depth}": share(
                        values=(line.is_right for line in cases if line.depth == depth)
                    )
                    for depth in sorted({line.depth for line in cases})
                },
                "worked_in_simulation": share(
                    values=(line.works_in_simulation for line in cases)
                ),
            },
            "newcomers_judged_rightly": share(
                values=(line.is_right for line in newcomers)
            ),
            "newcomers_longest_seconds": max(
                (line.seconds for line in newcomers), default=None
            ),
            "entries_written_wrongly": dict(
                sorted(Counter(line.style for line in writing if line.is_wrong).items())
            ),
            "answers_that_were_shown": share(
                values=(line.is_shown for line in [*found, *cases, *newcomers])
            ),
            "usage_for_one_lot": self.describe_usage(runs=runs),
        }

    @staticmethod
    def describe_usage(*, runs: dict[int, SavedRun]) -> dict[str, dict[str, float]]:
        """
        :param runs: Runs of one solution at one size, by their lots.
        :return: What one lot needs on average for each step.
        """
        lines = [
            line
            for run in runs.values()
            for line in run.lines
            if isinstance(line, UsageLine)
        ]
        return {
            step: {
                "input_tokens": round(
                    sum(one.input_tokens for one in some) / len(runs)
                ),
                "output_tokens": round(
                    sum(one.output_tokens for one in some) / len(runs)
                ),
                "dollars": round(sum(one.dollars for one in some) / len(runs), 4),
                "seconds": round(sum(one.seconds for one in some) / len(runs), 1),
            }
            for step in sorted({line.decision for line in lines})
            for some in [[line for line in lines if line.decision == step]]
        }

    # %% everything

    def count_everything(self) -> dict[str, Any]:
        """
        :return: The whole result.
        """
        groups = {
            size: [
                solution
                for solution in SolutionName
                if self.choose(solution=solution, size=size)
            ]
            for size in CountedSize
        }
        hypotheses = [
            *(self.compare(requirement=one) for one in Requirement.list_all()),
            self.weigh_spoiled_entries(),
            self.time_newcomers(),
        ]
        large = CountedSize.LARGE
        return {
            "counted_runs": sorted(
                path.parent.name for path in self.folder.glob("*/run.json")
            ),
            "faults_found": {
                solution.value: self.describe(solution=solution, size=large)["faults"][
                    "all"
                ]["main_measure"]
                for solution in groups[large]
            },
            "hypotheses": [one for one in hypotheses if one is not None],
            "measured": {
                str(int(size)): {
                    solution.value: self.describe(solution=solution, size=size)
                    for solution in solutions
                }
                for size, solutions in groups.items()
                if solutions
            },
            "dollars": round(sum(run.dollars for run in self.runs), 2),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=Path(__file__).parent / "runs")
    saved = SavedRuns(folder=parser.parse_args().runs)
    print(json.dumps(saved.count_everything(), indent=1))
