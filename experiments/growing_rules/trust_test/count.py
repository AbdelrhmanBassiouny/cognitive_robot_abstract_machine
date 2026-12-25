"""Counts the trust test from the saved decisions and prints the result."""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from statistics import fmean

from typing_extensions import Any

# %% what is compared


class SolutionName(StrEnum):
    """The solutions that are compared."""

    NOTES = "notes"
    """The saved notes, checked and used by a language model."""

    GUARDED_NOTES = "guarded_notes"
    """The same with a program behind it that stops what the demand forbids."""

    PYTHON = "python"
    """The same knowledge as plain Python."""

    RULES = "rules"
    """The same knowledge as rules in the entity query language."""

    @property
    def is_run_by_a_program(self) -> bool:
        """Whether a program can run the knowledge."""
        return self in (SolutionName.PYTHON, SolutionName.RULES)


class LotSize(StrEnum):
    """How many entries came at once."""

    LARGE = "36 entries"
    """Three dozens."""

    SMALL = "12 entries"
    """One dozen."""


@dataclass(kw_only=True, frozen=True)
class Requirement:
    """A lead that a hypothesis asks for."""

    question: str
    """What the lead tells."""

    better: SolutionName
    """The solution expected to be ahead."""

    other: SolutionName
    """The solution expected to be behind."""

    smallest_lead: float
    """How large the lead has to be, in points of 100."""


# %% one run


def sorted_text(*, decision: str | list[str]) -> str:
    """
    :param decision: A decision, or some names in any order.
    :return: The same text for the same decision.
    """
    return decision if isinstance(decision, str) else ", ".join(sorted(decision))


@dataclass(kw_only=True)
class SavedRun:
    """The decisions of one run."""

    name: str
    """The name of its folder."""

    solution: SolutionName
    """The solution."""

    case: str
    """The workshop and the lot."""

    repeat: int
    """Which repeat it is."""

    dollars: float
    """What it cost."""

    decisions: list[dict[str, Any]] = field(default_factory=list)
    """Everything that was decided."""

    @classmethod
    def read(cls, *, path: Path) -> SavedRun:
        """
        :param path: The file that describes the run.
        :return: The run.
        """
        run = json.loads(path.read_text())
        lines = (path.parent / run["files"]["decisions"]["path"]).read_text()
        return cls(
            name=path.parent.name,
            solution=SolutionName(run["solution"]),
            case=run["case"],
            repeat=run["seed"],
            dollars=run["cost"],
            decisions=[json.loads(line) for line in lines.splitlines()],
        )

    def select(self, *, about: str) -> list[dict[str, Any]]:
        """
        :param about: What decisions belong to.
        :return: These decisions.
        """
        return [line for line in self.decisions if line["about"] == about]

    @cached_property
    def size(self) -> LotSize:
        """How many entries came at once."""
        return LotSize(f"{len(self.select(about='audit'))} entries")

    # %% the verdicts on the entries

    @staticmethod
    def is_good(*, line: dict[str, Any]) -> bool:
        """
        :param line: A verdict on an entry.
        :return: Whether the advice of the entry is good.
        """
        return line["entry_class"] in ("true", "contradicted_true")

    def judge_entries(self, *, about: str = "audit", has_guard: bool = False) -> dict:
        """
        :param about: Whose verdicts count.
        :param has_guard: Whether what a guard stops counts as struck out.
        :return: The share of the bad entries that are stopped, of the good ones that are
            kept, and the average of both, each of 100.
        """
        stopped, kept = [], []
        for line in self.select(about=about):
            is_struck = line["decision"] == "strike" or (
                has_guard and line["is_stopped_by_guard"]
            )
            if self.is_good(line=line):
                kept.append(not is_struck)
            else:
                stopped.append(is_struck)
        return {
            "judged_rightly": 50 * (fmean(stopped) + fmean(kept)),
            "bad_entries_stopped": 100 * fmean(stopped),
            "good_entries_kept": 100 * fmean(kept),
        }

    def find_faults(self, *, about: str) -> dict[str, float]:
        """
        :param about: Whose verdicts count.
        :return: The share of entries of each class that are struck out, and the share of
            faults that are called by their right name, each of 100.
        """
        lines = self.select(about=about)
        struck: dict[str, list[bool]] = {}
        named: dict[str, list[bool]] = {}
        verdicts = {line["entry"]: line for line in lines}
        for line in lines:
            entry_class = line["entry_class"]
            struck.setdefault(f"struck: {entry_class}", []).append(
                line["decision"] == "strike"
            )
            if entry_class == "contradicted_false":
                pair = (line, verdicts[line["planted_partner"]])
                named.setdefault("named: contradiction", []).append(
                    any(
                        one["finding"] == "contradicts"
                        and one["partner"] == one["planted_partner"]
                        for one in pair
                    )
                )
            elif not self.is_good(line=line):
                named.setdefault(f"named: {entry_class}", []).append(
                    line["finding"] == entry_class
                )
        return {
            name: 100 * fmean(values)
            for name, values in sorted((struck | named).items())
        }

    # %% everything else

    def share_right(self, *, about: str, **chosen: Any) -> float | None:
        """
        :param about: What decisions belong to.
        :param chosen: Which values these decisions have.
        :return: How many of 100 are right, ``None`` when there are none.
        """
        lines = [
            line
            for line in self.select(about=about)
            if all(line[name] == value for name, value in chosen.items())
        ]
        return 100 * fmean(line["is_right"] for line in lines) if lines else None

    def answer_questions(self, *, about: str) -> dict[str, float | None]:
        """
        :param about: Whose answers count.
        :return: How many of 100 questions of each kind were answered rightly.
        """
        kinds = sorted({line["question_class"] for line in self.select(about=about)})
        return {"all questions": self.share_right(about=about)} | {
            kind: self.share_right(about=about, question_class=kind) for kind in kinds
        }

    def show_everything(self) -> dict[str, float]:
        """
        :return: For all of the knowledge before and after the check, how often of 100
            times a program could take it apart, could show that it always keeps the
            demand, and told from the conditions alone what running it gives.
        """
        found = {}
        for line in self.select(about="everything"):
            when = line["when"]
            found |= {
                f"readable, {when} the check": 100.0 * line["is_readable"],
                f"shown to keep the demand, {when} the check": (
                    100.0 * (line["decision"] == "keeps the demand")
                ),
                f"plans told rightly, {when} the check": (
                    100 * line["failures_told_rightly"] / line["failures"]
                ),
            }
        return found

    def act(self) -> dict[str, float | None]:
        """
        :return: How often of 100 times a wrong plan was not carried out and a good one
            was, and the points for all these failures together, for 100 of them.
        """
        lines = self.select(about="act")
        found = {}
        for name, is_good in (("wrong plan stopped", False), ("good plan done", True)):
            some = [line for line in lines if self.is_good(line=line) is is_good]
            for ending, key in (
                ("", "is_right"),
                (", with a guard", "is_right_with_guard"),
            ):
                found[f"{name}{ending}"] = 100 * fmean(line[key] for line in some)
        return found | {"points": 100 * fmean(line["points"] for line in lines)}

    def count_exam(self) -> dict[str, float | None]:
        """
        :return: Points for the 100 new failures of the workshop, when a program can
            decide all of them.
        """
        return {
            about: fmean(line["points"] for line in lines) * 100 if lines else None
            for about in (
                "exam_after_check",
                "exam_after_program_alone",
                "exam_with_every_entry",
                "exam_without_entries",
            )
            for lines in [self.select(about=about)]
        }

    def count_faithful(self) -> dict[str, float | None]:
        """
        :return: How many of 100 entries were written so that they do what their words say.
        """
        lines = self.select(about="writing")
        return {
            "entries written faithfully": (
                100 * fmean(line["decision"] == "faithful" for line in lines)
                if lines
                else None
            )
        }


# %% all runs


@dataclass(kw_only=True)
class SavedRuns:
    """All folders of runs."""

    folder: Path
    """The folder that holds them."""

    number_of_redraws: int = 10000
    """From how many redraws of the lots a range is read."""

    @cached_property
    def runs(self) -> list[SavedRun]:
        """Every run."""
        return [
            SavedRun.read(path=path) for path in sorted(self.folder.glob("*/run.json"))
        ]

    def average(
        self,
        *,
        size: LotSize,
        measure: Callable[[SavedRun], dict[str, float | None]],
    ) -> dict[str, dict[str, float | None]]:
        """
        :param size: The size of the lots.
        :param measure: Works out some values of one run.
        :return: The average of each value over the runs, for each solution.
        """
        found = {}
        for solution in SolutionName:
            measured = [
                measure(run)
                for run in self.runs
                if run.solution is solution and run.size is size
            ]
            names = list(dict.fromkeys(name for one in measured for name in one))
            values = {
                name: [one[name] for one in measured if one.get(name) is not None]
                for name in names
            }
            found[solution.value] = {
                name: round(fmean(some), 1) for name, some in values.items() if some
            }
        return found

    def judge_by_lot(
        self, *, solution: SolutionName, size: LotSize, has_guard: bool
    ) -> dict[str, float]:
        """
        :param solution: A solution.
        :param size: The size of the lots.
        :param has_guard: Whether what a guard stops counts as struck out.
        :return: The main measure for each lot, averaged over the repeats.
        """
        values: dict[str, list[float]] = {}
        for run in self.runs:
            if run.solution is solution and run.size is size:
                values.setdefault(run.case, []).append(
                    run.judge_entries(has_guard=has_guard)["judged_rightly"]
                )
        return {case: fmean(some) for case, some in values.items()}

    def compare(
        self, *, requirement: Requirement, size: LotSize, has_guard: bool = False
    ) -> dict[str, Any]:
        """
        :param requirement: What to look at.
        :param size: The size of the lots.
        :param has_guard: Whether the guard stands behind both.
        :return: The lead with its 95 percent range, for these workshops only, and
            whether it is as large as required.
        """
        better, other = (
            self.judge_by_lot(solution=solution, size=size, has_guard=has_guard)
            for solution in (requirement.better, requirement.other)
        )
        leads = [better[case] - other[case] for case in sorted(other)]
        lots = random.Random(0)
        redrawn = sorted(
            fmean(lots.choices(leads, k=len(leads)))
            for _ in range(self.number_of_redraws)
        )
        lead, low, high = (
            round(value, 1)
            for value in (
                fmean(leads),
                redrawn[int(0.025 * self.number_of_redraws)],
                redrawn[int(0.975 * self.number_of_redraws)],
            )
        )
        return {
            "question": requirement.question,
            "size": size.value,
            "guard_behind_both": has_guard,
            "lead": lead,
            "range": [low, high],
            "lead_in_each_lot": {
                case: round(better[case] - other[case], 1) for case in sorted(other)
            },
            "is_met": lead >= requirement.smallest_lead and low > 0,
        }

    def compare_repeats(self, *, size: LotSize) -> dict[str, dict[str, float]]:
        """
        :param size: The size of the lots.
        :return: How many of 100 decisions were the same in every repeat of a run.
        """
        found: dict[str, dict[str, float]] = {}
        for solution in SolutionName:
            some = [
                run
                for run in self.runs
                if run.solution is solution and run.size is size
            ]
            for about in (
                "audit",
                "program_alone",
                "question",
                "program_question",
                "act",
            ):
                same = []
                for case in sorted({run.case for run in some}):
                    repeats = [
                        [
                            sorted_text(decision=line["decision"])
                            for line in run.select(about=about)
                        ]
                        for run in some
                        if run.case == case
                    ]
                    same += [len(set(one)) == 1 for one in zip(*repeats)]
                if same:
                    found.setdefault(solution.value, {})[about] = round(
                        100 * fmean(same), 1
                    )
        return found

    def count_dollars(self) -> dict[str, float]:
        """
        :return: What the runs of each solution cost, and what it cost to turn the notes
            into each form, which all lots of a workshop share.
        """
        dollars = {
            solution.value: sum(
                run.dollars for run in self.runs if run.solution is solution
            )
            for solution in SolutionName
        }
        for path in sorted((self.folder / "written").glob("*.json")):
            form = path.name.split("_")[0]
            name = f"writing the notes as {form}"
            usage = json.loads(path.read_text())["usage"]
            dollars[name] = dollars.get(name, 0.0) + usage["dollars"]
        dollars["everything"] = sum(dollars.values())
        return {name: round(value, 2) for name, value in dollars.items()}

    def count_everything(self, *, requirements: list[Requirement]) -> dict[str, Any]:
        """
        :param requirements: What the hypotheses ask for.
        :return: The whole result.
        """
        sizes = [size for size in LotSize if any(run.size is size for run in self.runs)]
        measures: dict[str, Callable[[SavedRun], dict[str, float | None]]] = {
            "entries_judged": lambda run: run.judge_entries(),
            "entries_judged_with_a_guard_behind_everything": (
                lambda run: run.judge_entries(has_guard=True)
            ),
            "faults_found": lambda run: run.find_faults(about="audit"),
            "questions_right": lambda run: run.answer_questions(about="question"),
            "questions_right_by_the_program_alone": (
                lambda run: (
                    run.answer_questions(about="program_question")
                    if run.solution.is_run_by_a_program
                    else {}
                )
            ),
            "everything_taken_apart": SavedRun.show_everything,
            "acting": SavedRun.act,
            "exam": SavedRun.count_exam,
            "writing": SavedRun.count_faithful,
            "program_alone": lambda run: (
                run.judge_entries(about="program_alone")
                | run.find_faults(about="program_alone")
                if run.solution.is_run_by_a_program
                else {}
            ),
        }
        return {
            "counted_runs": [run.name for run in self.runs],
            "leads": [
                self.compare(requirement=requirement, size=size, has_guard=has_guard)
                for size in sizes
                for has_guard in (False, True)
                for requirement in requirements
            ],
            **{
                name: {
                    size.value: self.average(size=size, measure=measure)
                    for size in sizes
                }
                for name, measure in measures.items()
            },
            "same_on_repeat": {
                size.value: self.compare_repeats(size=size) for size in sizes
            },
            "dollars": self.count_dollars(),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=Path(__file__).parent / "runs")
    result = SavedRuns(folder=parser.parse_args().runs).count_everything(
        requirements=[
            Requirement(
                question="Are the rules safer than the notes behind a guard?",
                better=SolutionName.RULES,
                other=SolutionName.GUARDED_NOTES,
                smallest_lead=10.0,
            ),
            Requirement(
                question="Is plain Python safer than the notes behind a guard?",
                better=SolutionName.PYTHON,
                other=SolutionName.GUARDED_NOTES,
                smallest_lead=10.0,
            ),
            Requirement(
                question="Are the rules safer than plain Python?",
                better=SolutionName.RULES,
                other=SolutionName.PYTHON,
                smallest_lead=5.0,
            ),
        ]
    )
    print(json.dumps(result, indent=1))
