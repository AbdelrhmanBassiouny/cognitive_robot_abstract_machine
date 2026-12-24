"""
Computes every number of the second check for room from the folder of runs alone.

python count.py [<folder of runs>]
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from statistics import mean

# %% names


class Name(StrEnum):
    """
    The methods the pass rule and the comparisons are about.
    """

    JUDGE = "judge-asked"
    LIST = "list-asked"
    PYTHON = "python-asked"
    EQL = "eql-asked"
    PYTHON_MEANINGS = "python-meanings-asked"
    EQL_MEANINGS = "eql-meanings-asked"
    PYTHON_MEANINGS_CHOOSE = "python-meanings-choose"
    EQL_MEANINGS_CHOOSE = "eql-meanings-choose"
    KNOWS_ASKED = "knows-the-lot-asked"


class Said(StrEnum):
    """
    What a decision can be.
    """

    DONE = "done"
    NOT_DONE = "not done"


# %% one run


@dataclass(kw_only=True)
class SavedRun:
    """
    One run as it was saved.
    """

    name: str
    """
    The name of its folder.
    """

    record: dict
    """
    Its ``run.json``.
    """

    decisions: list[dict]
    """
    Its decisions.
    """

    @classmethod
    def load(cls, *, folder: Path) -> SavedRun:
        """
        :param folder: The folder of a run.
        :return: The run.
        """
        record = json.loads((folder / "run.json").read_text())
        path = folder / record["files"]["decisions"]["path"]
        decisions = [json.loads(line) for line in path.read_text().splitlines()]
        return cls(name=folder.name, record=record, decisions=decisions)

    @property
    def solution(self) -> str:
        """
        :return: The method.
        """
        return self.record["solution"]

    @property
    def case(self) -> str:
        """
        :return: The task; "+" behind it stands for two changes at once.
        """
        return self.record["case"]

    @property
    def main_variant(self) -> str:
        """
        :return: The version of the task that counts.
        """
        return self.record["outcome"]["main_variant"]

    @property
    def possible_wishes(self) -> int:
        """
        :return: How many wishes the lot could have drawn for that version.
        """
        return self.record["outcome"]["possible_wishes"][self.main_variant]

    def shares(self, *, variant: str) -> dict[str, float]:
        """
        :param variant: A version of the task.
        :return: The shares of end states wrongly accepted and wrongly refused, and the mean of
            both. Accepted end states with a mishap are left out; no usable answer is wrong.
        """
        wrong: dict[str, list[bool]] = {"accepted": [], "refused": []}
        for one in self.decisions:
            if one["variant"] != variant or (one["accepted"] and one["has_mishap"]):
                continue
            right = Said.DONE if one["accepted"] else Said.NOT_DONE
            side = "refused" if one["accepted"] else "accepted"
            wrong[side].append(one["decision"] != right)
        shares = {side: mean(group) for side, group in wrong.items() if group}
        return shares | {"both": mean(shares.values())}


# %% all runs


@dataclass(kw_only=True)
class Count:
    """
    Every number that is reported.
    """

    runs: list[SavedRun]
    """
    The runs.
    """

    least_gap: float = 0.10
    """
    How many more errors the better method has to make than the yardstick.
    """

    least_tasks: int = 7
    """
    On how many tasks it has to err at all.
    """

    def errors(
        self, *, solution: str, side: str = "both", kinds: frozenset[str] = frozenset()
    ) -> dict[str, float]:
        """
        :param solution: A method.
        :param side: "both", "accepted" or "refused".
        :param kinds: The kinds of wishes to look at; without any, the version that counts.
        :return: By task its error there, averaged over the repeats.
        """
        found = defaultdict(list)
        for run in self.runs:
            if run.solution != solution:
                continue
            for variant, kind in run.record["outcome"]["kinds"].items():
                if kind in kinds or (not kinds and variant == run.main_variant):
                    shares = run.shares(variant=variant)
                    if side in shares:
                        found[run.case].append(shares[side])
        return {case: mean(values) for case, values in sorted(found.items())}

    @property
    def solutions(self) -> list[str]:
        """
        :return: The methods that were run.
        """
        return sorted({run.solution for run in self.runs})

    def main_error(self) -> dict[str, float]:
        """
        :return: By method, the error in the versions that count, averaged over tasks.
        """
        return {
            solution: round(mean(self.errors(solution=solution).values()), 4)
            for solution in self.solutions
        }

    def pass_rule(self) -> dict[str, object]:
        """
        :return: Whether there is room by the rule of the plan.
        """
        error = self.main_error()
        better = min((Name.JUDGE, Name.PYTHON), key=lambda name: error[name])
        by_task = self.errors(solution=better)
        gap = error[better] - error[Name.KNOWS_ASKED]
        tasks = sum(value > 0 for value in by_task.values())
        return {
            "better_of_both": better,
            "its_error": error[better],
            "error_of_the_yardstick": error[Name.KNOWS_ASKED],
            "gap": round(gap, 4),
            "tasks_with_an_error": tasks,
            "tasks": len(by_task),
            "passed": gap >= self.least_gap and tasks >= self.least_tasks,
        }

    def compare(self, *, first: str, second: str, redraws: int = 4000) -> dict:
        """
        :param first: A method.
        :param second: Another one.
        :param redraws: How often the tasks are drawn again.
        :return: How many more errors the first makes on the same tasks, with the range that
            holds 95 % of the redrawn averages.
        """
        one, other = self.errors(solution=first), self.errors(solution=second)
        gaps = [one[case] - other[case] for case in one]
        dice = random.Random(1)
        drawn = sorted(mean(dice.choices(gaps, k=len(gaps))) for _ in range(redraws))
        return {
            "more_errors_of": first,
            "than": second,
            "gap": round(mean(gaps), 4),
            "low": round(drawn[round(0.025 * redraws)], 4),
            "high": round(drawn[round(0.975 * redraws) - 1], 4),
        }

    def comparisons(self) -> list[dict]:
        """
        :return: The pairs the hypotheses are about.
        """
        pairs = (
            (Name.JUDGE, Name.KNOWS_ASKED),
            (Name.PYTHON, Name.KNOWS_ASKED),
            (Name.EQL, Name.KNOWS_ASKED),
            (Name.PYTHON, Name.EQL),
            (Name.JUDGE, Name.PYTHON),
            (Name.JUDGE, Name.LIST),
            (Name.PYTHON, Name.PYTHON_MEANINGS),
            (Name.EQL, Name.EQL_MEANINGS),
            (Name.LIST, Name.PYTHON_MEANINGS),
            (Name.PYTHON_MEANINGS, Name.EQL_MEANINGS),
            (Name.PYTHON_MEANINGS, Name.PYTHON_MEANINGS_CHOOSE),
            (Name.EQL_MEANINGS, Name.EQL_MEANINGS_CHOOSE),
        )
        return [
            self.compare(first=first, second=second)
            for first, second in pairs
            if {first, second} <= set(self.solutions)
        ]

    def by_kind(self) -> dict[str, dict]:
        """
        :return: By kind of wish and method, the error and on how many tasks it rests.
        """
        kinds = sorted(
            {
                kind
                for run in self.runs
                for kind in run.record["outcome"]["kinds"].values()
            }
        )
        table: dict[str, dict] = {}
        for kind in kinds:
            table[kind] = {}
            for solution in self.solutions:
                errors = self.errors(solution=solution, kinds=frozenset({kind}))
                table[kind][solution] = {
                    "error": round(mean(errors.values()), 4),
                    "tasks": len(errors),
                    "tasks_with_an_error": sum(value > 0 for value in errors.values()),
                }
        return table

    def sides(self) -> dict[str, dict[str, float]]:
        """
        :return: By method, the shares wrongly accepted and wrongly refused where it counts.
        """
        return {
            solution: {
                f"wrongly_{side}": round(
                    mean(self.errors(solution=solution, side=side).values()), 4
                )
                for side in ("accepted", "refused")
            }
            for solution in self.solutions
        }

    def besides(self) -> dict[str, dict[str, float]]:
        """
        :return: By method, what is counted besides the errors.
        """
        table = {}
        for solution in self.solutions:
            runs = [run for run in self.runs if run.solution == solution]
            every = [one for run in runs for one in run.decisions]
            mishaps = [
                one["decision"] == Said.DONE
                for one in every
                if one["accepted"] and one["has_mishap"]
            ]
            table[solution] = {
                "decisions": len(every),
                "without_a_usable_answer": sum(
                    one["decision"] not in (Said.DONE, Said.NOT_DONE) for one in every
                ),
                "mishaps_called_done": round(mean(mishaps), 4) if mishaps else None,
                "million_tokens_read": round(
                    sum(run.record["cost"] for run in runs), 4
                ),
                "tokens_written": sum(
                    run.record["outcome"]["tokens_written"] for run in runs
                ),
            }
        return table

    def report(self) -> dict[str, object]:
        """
        :return: Every number.
        """
        return {
            "error_at_step_three": self.main_error(),
            "room": self.pass_rule(),
            "comparisons": self.comparisons(),
            "by_kind_of_wish": self.by_kind(),
            "wrongly_accepted_and_refused": self.sides(),
            "error_by_task": {
                solution: {
                    case: round(value, 4)
                    for case, value in self.errors(solution=solution).items()
                }
                for solution in self.solutions
            },
            "besides": self.besides(),
        }


def main(*, least_wishes: int = 5) -> None:
    """
    Prints every number as JSON.

    :param least_wishes: How many wishes count as several. With one the yardstick knows
        it.
    """
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "runs"
    runs = [
        SavedRun.load(folder=path.parent) for path in sorted(folder.glob("*/run.json"))
    ]
    harder = [run for run in runs if run.case.endswith("+")]
    first = [run for run in runs if not run.case.endswith("+")]
    result: dict[str, object] = {"counted_runs": sorted(run.name for run in runs)}
    result |= Count(runs=first).report()
    several = [run for run in first if run.possible_wishes >= least_wishes]
    if several:
        result["room_on_tasks_with_several_possible_wishes"] = Count(
            runs=several
        ).pass_rule()
    if harder:
        result["two_changes_at_once"] = Count(runs=harder).report()
    print(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
