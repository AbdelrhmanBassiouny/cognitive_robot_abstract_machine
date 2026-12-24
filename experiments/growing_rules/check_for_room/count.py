"""
Counts the check for room from the saved decisions and prints the result.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from enum import Enum, StrEnum
from pathlib import Path
from statistics import fmean, pstdev

# %% what is counted


class Points(float, Enum):
    """
    What the outcome of a plan counts.
    """

    SOLVED = 1.0
    """
    The task is done.
    """

    CALLED = 0.0
    """
    A person was called.
    """

    NOT_SOLVED = -0.25
    """
    Nothing broke and the task is not done.
    """

    BROKEN = -1.0
    """
    Something broke or was spilled.
    """


class SolutionName(StrEnum):
    """
    The solutions that are compared.
    """

    BEST_POSSIBLE = "best_possible"
    """
    The ceiling: knows the true facts and has seen every plan on other failures.
    """

    FACTS_GIVEN = "facts_given"
    """
    The control: a language model that is told the true facts.
    """

    NOTES = "notes"
    """
    A language model with its own notes.
    """

    WITHOUT_MEMORY = "without_memory"
    """
    A language model that sees only the failure before it.
    """


@dataclass(kw_only=True, frozen=True)
class Requirement:
    """
    A lead that has to be there, so that the long run may start.
    """

    question: str
    """
    What the lead tells.
    """

    better: SolutionName
    """
    The solution expected to be ahead.
    """

    other: SolutionName
    """
    The solution expected to be behind.
    """

    smallest_lead: float
    """
    How large the lead has to be, in points per 100 failures.
    """

    is_whole_range_above: bool = False
    """
    Whether the lower end of the range has to be above it, and not only the lead.
    """


# %% counting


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
    From how many redraws of the failures a range is read.
    """

    names: list[str] = field(default_factory=list)
    """
    The names of the folders.
    """

    points: dict[str, dict[int, dict[str, float]]] = field(default_factory=dict)
    """
    What each decision in an exam counts, by the solution, by the number of failures
    before the exam, and by the failure.
    """

    def read(self) -> None:
        """
        Read the decisions of every run.
        """
        for path in sorted(self.folder.glob("*/run.json")):
            run = json.loads(path.read_text())
            self.names.append(path.parent.name)
            lines = (path.parent / run["files"]["decisions"]["path"]).read_text()
            for decision in map(json.loads, lines.splitlines()):
                if decision["entry"] != "exam":
                    continue
                failure = f"{run['case']} {decision['number']}"
                self.points.setdefault(run["solution"], {}).setdefault(
                    decision["after"], {}
                )[failure] = Points[decision["outcome"]].value

    def average(self, *, after: int) -> dict[str, float]:
        """
        :param after: After how many failures the exams were.
        :return: Points per 100 failures of each solution that took them.
        """
        return {
            solution: round(100 * fmean(exams[after].values()), 1)
            for solution, exams in sorted(self.points.items())
            if after in exams
        }

    def compare(self, *, requirement: Requirement) -> dict[str, object]:
        """
        :param requirement: What to look at.
        :return: The lead after 300 failures with its 95 percent range, for these
            workshops only, and whether it is as large as required.
        """
        better = self.points[requirement.better][300]
        other = self.points[requirement.other][300]
        leads = [better[failure] - other[failure] for failure in sorted(other)]
        lots = random.Random(0)
        redrawn = sorted(
            fmean(lots.choices(leads, k=len(leads)))
            for _ in range(self.number_of_redraws)
        )
        lead, low, high = (
            round(100 * value, 1)
            for value in (
                fmean(leads),
                redrawn[int(0.025 * self.number_of_redraws)],
                redrawn[int(0.975 * self.number_of_redraws)],
            )
        )
        if requirement.is_whole_range_above:
            is_met = low > requirement.smallest_lead
        else:
            is_met = lead >= requirement.smallest_lead
        return {
            "question": requirement.question,
            "lead": lead,
            "range": [low, high],
            "failures": len(leads),
            "deviation_at_one_failure": round(pstdev(leads), 3),
            "is_met": is_met,
        }


if __name__ == "__main__":
    runs = SavedRuns(folder=Path(__file__).parent / "runs")
    runs.read()
    requirements = [
        Requirement(
            question="Is there room?",
            better=SolutionName.BEST_POSSIBLE,
            other=SolutionName.NOTES,
            smallest_lead=10.0,
        ),
        Requirement(
            question="Is it room for a memory?",
            better=SolutionName.FACTS_GIVEN,
            other=SolutionName.NOTES,
            smallest_lead=5.0,
        ),
        Requirement(
            question="Is there anything to remember?",
            better=SolutionName.NOTES,
            other=SolutionName.WITHOUT_MEMORY,
            smallest_lead=0.0,
            is_whole_range_above=True,
        ),
    ]
    result = {
        "counted_runs": runs.names,
        "points_after_300": runs.average(after=300),
        "points_after": {
            str(after): runs.average(after=after) for after in (10, 30, 100, 200, 300)
        },
        "leads": [
            runs.compare(requirement=requirement)
            for requirement in requirements
            if {requirement.better, requirement.other} <= runs.points.keys()
        ],
    }
    print(json.dumps(result, indent=1))
