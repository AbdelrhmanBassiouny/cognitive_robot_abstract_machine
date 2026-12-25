"""
Counts the runs with growing knowledge from the saved decisions and prints the result.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from statistics import fmean

from typing_extensions import Any, Self

# %% what is compared


class SolutionName(StrEnum):
    """
    The solutions that are compared.
    """

    NOTES = "notes"
    """
    Entries in words that a language model reads.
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
    Alarms that point at no planted fault.
    """

    def __add__(self, other: Found) -> Found:
        """
        Both together.
        """
        return Found(
            found=self.found + other.found,
            missed=self.missed + other.missed,
            false_alarms=self.false_alarms + other.false_alarms,
        )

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
    One solution at one size.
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

    decisions: list[dict[str, Any]]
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
            decisions=[json.loads(line) for line in lines.splitlines()],
        )

    def select(self, *, about: str) -> list[dict[str, Any]]:
        """
        :param about: What decisions belong to.
        :return: These decisions.
        """
        return [line for line in self.decisions if line["about"] == about]

    def count_places(self) -> dict[tuple[int, str], Found]:
        """
        :return: What was found among the entries of each place of this lot; only entries
            of one place can disturb each other.
        """
        found: dict[tuple[int, str], Found] = {}
        for line in self.decisions:
            match line:
                case {"about": "fault", "decision": decision}:
                    is_found = decision == "found"
                    more = Found(found=is_found, missed=not is_found)
                case {"about": "false_alarm"}:
                    more = Found(false_alarms=1)
                case _:
                    continue
            place = (self.lot_number, line["place"])
            found[place] = found.get(place, Found()) + more
        return found


# %% what a hypothesis asks for


@dataclass(kw_only=True, frozen=True)
class Requirement:
    """
    How far one group of runs has to be ahead of another in the main measure.
    """

    hypothesis: str
    """
    Its name in the plan.
    """

    better: SolutionName
    """
    The solution that should be ahead.
    """

    other: SolutionName
    """
    The solution it is compared with.
    """

    size: int | None
    """
    At which size, ``None`` for all sizes together.
    """

    other_size: int | None = None
    """
    At which size the other is taken, ``None`` for the same.
    """

    smallest_lead: float = 10.0
    """
    How many points of 100 it has to be ahead.
    """


@dataclass(kw_only=True, frozen=True)
class CostRequirement:
    """
    How many times as much one step has to cost with notes as with another solution, at
    the largest size.
    """

    step: str
    """
    The step, as :meth:`SavedRuns.describe_usage` names it.
    """

    other: SolutionName
    """
    The solution that should be cheaper.
    """

    smallest_ratio: float = 3.0
    """
    How many times as much it has to be.
    """


# %% all runs


def share(*, lines: list[dict[str, Any]], is_counted: Callable[..., bool]) -> float:
    """
    :param lines: Some decisions, at least one.
    :param is_counted: Tells which of them count.
    :return: How many of 100 of them count.
    """
    return round(100 * fmean(is_counted(line) for line in lines), 1)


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
    From how many redraws of the places a range is read.
    """

    @cached_property
    def runs(self) -> list[SavedRun]:
        """
        Every run.
        """
        return [
            SavedRun.read(path=path) for path in sorted(self.folder.glob("*/run.json"))
        ]

    @property
    def sizes(self) -> list[int]:
        """
        Every size.
        """
        return sorted({run.size for run in self.runs})

    def add_up(self, *, solution: SolutionName, size: int | None = None) -> Found:
        """
        :param solution: A solution.
        :param size: A size, ``None`` for every size.
        :return: What was found in all of its lots together.
        """
        runs = self.choose(solution=solution, size=size)
        return sum(
            (one for run in runs for one in run.count_places().values()), start=Found()
        )

    def choose(
        self, *, solution: SolutionName, size: int | None = None
    ) -> list[SavedRun]:
        """
        :param solution: A solution.
        :param size: A size, ``None`` for every size.
        :return: Its runs at this size, one for each lot.
        """
        return [
            run
            for run in self.runs
            if run.solution is solution and size in (None, run.size)
        ]

    def collect(
        self, *, about: str, solution: SolutionName, size: int
    ) -> list[dict[str, Any]]:
        """
        :param about: What decisions belong to.
        :param solution: A solution.
        :param size: A size.
        :return: These decisions of all lots.
        """
        return [
            line
            for run in self.choose(solution=solution, size=size)
            for line in run.select(about=about)
        ]

    # %% leads

    def compare(self, *, requirement: Requirement) -> dict[str, Any]:
        """
        :param requirement: What to look at.
        :return: The lead in the main measure with its 95 percent range, and whether it is
            as large as required.
        """
        other_size = requirement.other_size or requirement.size
        better, other = (
            [run.count_places() for run in self.choose(solution=solution, size=size)]
            for solution, size in (
                (requirement.better, requirement.size),
                (requirement.other, other_size),
            )
        )
        places = sorted({place for run in [*better, *other] for place in run})

        def find_lead(some: list[tuple[int, str]]) -> float:
            """
            :param some: Places, some of them more than once.
            :return: The lead when these are all the places there are.
            """
            marks = [
                sum(
                    (run.get(place, Found()) for run in runs for place in some),
                    start=Found(),
                ).mark
                for runs in (better, other)
            ]
            return marks[0] - marks[1]

        lots = random.Random(0)
        redrawn = sorted(
            find_lead(lots.choices(places, k=len(places)))
            for _ in range(self.number_of_redraws)
        )
        lead, low, high = (
            round(value, 1)
            for value in (
                find_lead(places),
                redrawn[int(0.025 * self.number_of_redraws)],
                redrawn[int(0.975 * self.number_of_redraws)],
            )
        )
        return {
            "hypothesis": requirement.hypothesis,
            "ahead": f"{requirement.better.value}, {requirement.size or 'all sizes'}",
            "behind": f"{requirement.other.value}, {other_size or 'all sizes'}",
            "required": requirement.smallest_lead,
            "lead": lead,
            "range": [low, high],
            "is_met": lead >= requirement.smallest_lead and low > 0,
        }

    def compare_costs(self, *, requirement: CostRequirement) -> dict[str, Any]:
        """
        :param requirement: What to look at.
        :return: The dollars of both and how many times as much the notes cost.
        """
        size = self.sizes[-1]
        notes, other = (
            self.describe_usage(solution=solution, size=size)[requirement.step][
                "dollars"
            ]
            for solution in (SolutionName.NOTES, requirement.other)
        )
        ratio = round(notes / other, 1)
        return {
            "hypothesis": f"notes-cost-more-than-{requirement.other.value}-for-"
            f"{requirement.step.replace('_', '-')}",
            "size": size,
            "notes": notes,
            requirement.other.value: other,
            "required": requirement.smallest_ratio,
            "ratio": ratio,
            "is_met": ratio >= requirement.smallest_ratio,
        }

    # %% one solution at one size

    def describe(self, *, solution: SolutionName, size: int) -> dict[str, Any]:
        """
        :param solution: A solution.
        :param size: A size.
        :return: Everything that was measured, over all lots.
        """
        faults, newcomers, questions, writing = (
            self.collect(about=about, solution=solution, size=size)
            for about in ("fault", "newcomer", "question", "writing")
        )
        total = self.add_up(solution=solution, size=size)
        return {
            "main_measure": round(total.mark, 1),
            "faults_found": total.found,
            "faults_missed": total.missed,
            "false_alarms": total.false_alarms,
            "missed_faults_by_kind": dict(
                Counter(
                    f"{line['fault']}, {line['style']}"
                    for line in faults
                    if line["decision"] == "missed"
                )
            ),
            "false_alarms_by_kind_and_style": dict(
                Counter(
                    f"{line['decision']['fault']}, {' and '.join(line['styles'])}"
                    for line in self.collect(
                        about="false_alarm", solution=solution, size=size
                    )
                )
            ),
            "found_faults_named_rightly": share(
                lines=[line for line in faults if line["decision"] == "found"]
                or faults,
                is_counted=lambda line: line["is_named_rightly"],
            ),
            "newcomers_judged_rightly": share(
                lines=newcomers, is_counted=lambda line: line["is_right"]
            ),
            "false_alarms_about_newcomers": sum(
                line["false_alarms"] for line in newcomers
            ),
            "questions_right": {
                kind: share(
                    lines=[
                        line for line in questions if line["question_class"] == kind
                    ],
                    is_counted=lambda line: line["is_right"],
                )
                for kind in ("one failure", "described")
            },
            "entries_written_faithfully": {
                style: share(
                    lines=[line for line in writing if line["style"] == style],
                    is_counted=lambda line: line["decision"] == "faithful",
                )
                for style in ("strict", "everyday")
                if writing
            },
            "usage_for_one_lot": self.describe_usage(solution=solution, size=size),
        }

    def describe_usage(
        self, *, solution: SolutionName, size: int
    ) -> dict[str, dict[str, float]]:
        """
        :param solution: A solution.
        :param size: A size.
        :return: What one lot needs on average for each step. Written forms are written
            down in the preparation; notes are sorted there, which only makes it cheaper
            to check one new entry.
        """
        lines = self.collect(about="usage", solution=solution, size=size)
        number_of_lots = len(self.choose(solution=solution, size=size))
        steps = {
            "preparation": (("prepare",), 1),
            "first_check_with_preparation": (("prepare", "check"), 1),
            "one_new_entry": (("newcomer",), 4),
            "all_questions": (("questions",), 1),
        }
        return {
            name: {
                unit: round(
                    sum(line[unit] for line in lines if line["decision"] in some)
                    / number_of_lots
                    / number_of_times,
                    4,
                )
                for unit in ("input_tokens", "output_tokens", "dollars", "seconds")
            }
            for name, (some, number_of_times) in steps.items()
        }

    def count_everything(
        self,
        *,
        requirements: list[Requirement],
        cost_requirements: list[CostRequirement],
    ) -> dict[str, Any]:
        """
        :param requirements: What the hypotheses ask of the main measure.
        :param cost_requirements: What they ask of the costs.
        :return: The whole result.
        """
        return {
            "counted_runs": sorted(
                path.parent.name for path in self.folder.glob("*/run.json")
            ),
            "faults_found": {
                solution.value: round(self.add_up(solution=solution).mark, 1)
                for solution in SolutionName
                if self.choose(solution=solution)
            },
            "leads": [
                self.compare(requirement=requirement) for requirement in requirements
            ],
            "costs": [
                self.compare_costs(requirement=requirement)
                for requirement in cost_requirements
            ],
            "measured": {
                str(size): {
                    solution.value: self.describe(solution=solution, size=size)
                    for solution in SolutionName
                    if self.choose(solution=solution, size=size)
                }
                for size in self.sizes
            },
            "dollars": round(sum(run.dollars for run in self.runs), 2),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=Path(__file__).parent / "runs")
    saved = SavedRuns(folder=parser.parse_args().runs)
    result = saved.count_everything(
        requirements=[
            *(
                Requirement(
                    hypothesis=f"{better.value}-over-guarded-notes-{size}",
                    better=better,
                    other=SolutionName.GUARDED_NOTES,
                    size=size,
                )
                for size in saved.sizes
                for better in (SolutionName.RULES, SolutionName.PYTHON)
            ),
            *(
                Requirement(
                    hypothesis=f"rules-over-python-{size}",
                    better=SolutionName.RULES,
                    other=SolutionName.PYTHON,
                    size=size,
                    smallest_lead=5.0,
                )
                for size in saved.sizes
            ),
            Requirement(
                hypothesis="size-matters-for-notes",
                better=SolutionName.GUARDED_NOTES,
                other=SolutionName.GUARDED_NOTES,
                size=saved.sizes[0],
                other_size=saved.sizes[-1],
            ),
        ],
        cost_requirements=[
            CostRequirement(step=step, other=other)
            for step in ("one_new_entry", "all_questions")
            for other in (SolutionName.PYTHON, SolutionName.RULES)
        ],
    )
    print(json.dumps(result, indent=1))
