"""
Simulates the failures of a workshop once and stores what every plan makes of them, so
that all solutions meet exactly the same world.
"""

from __future__ import annotations

import argparse
import gzip
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, replace
from pathlib import Path

from typing_extensions import Any, Self

from failures import Colour, Ending, Failure, ObjectKind, Outcome, Plan
from workshop import Workshop
from workshop_runs import SimulatedFailure

# %% one stored failure


@dataclass(kw_only=True)
class StoredFailure:
    """
    A failure with everything that could come of it.
    """

    failure: Failure
    """
    What the robot measured.
    """

    outcomes: dict[Plan, Outcome]
    """
    What each plan leads to.

    A solution only learns of the plans it tries.
    """

    seconds: dict[Plan, float]
    """
    How long each plan takes, in seconds of the robot's time.
    """

    is_exam: bool
    """
    Whether it belongs to the exam and not to the stream.
    """

    truth: dict[str, Any]
    """
    What is really wrong.

    Only the evaluation reads it, never a solution.
    """

    @classmethod
    def from_simulation(cls, *, simulated: SimulatedFailure, is_exam: bool) -> Self:
        """
        :param simulated: A simulated failure.
        :param is_exam: Whether it belongs to the exam.
        :return: What is stored of it.
        """
        case, period = simulated.circumstances.case, simulated.circumstances.period
        colour = simulated.circumstances.colour
        return cls(
            failure=simulated.failure,
            outcomes=simulated.outcomes,
            seconds=simulated.seconds,
            is_exam=is_exam,
            truth={
                "seed": case.seed,
                "causes": {
                    problem.source.value: round(problem.strength, 3)
                    for problem in case.problems
                },
                "damage_limit": round(case.damage_limit, 1),
                "strength": period.strengths[case.task][colour].name,
                "period": period.first_number,
            },
        )

    def to_json(self) -> dict[str, Any]:
        """
        :return: The failure as plain values.
        """
        return {
            "failure": self.failure.known,
            "outcomes": {
                plan.name: found.name for plan, found in self.outcomes.items()
            },
            "seconds": {plan.name: value for plan, value in self.seconds.items()},
            "is_exam": self.is_exam,
            "truth": self.truth,
        }

    @classmethod
    def from_json(cls, *, data: dict[str, Any]) -> Self:
        """
        :param data: What :meth:`to_json` returned.
        :return: The failure.
        """
        known = data["failure"]
        return cls(
            failure=Failure(
                **known
                | {
                    "kind": ObjectKind[known["kind"]],
                    "colour": Colour[known["colour"]],
                    "ending": Ending[known["ending"]],
                }
            ),
            outcomes={
                Plan[name]: Outcome[found] for name, found in data["outcomes"].items()
            },
            seconds={Plan[name]: value for name, value in data["seconds"].items()},
            is_exam=data["is_exam"],
            truth=data["truth"],
        )

    def renumbered(self, *, number: int) -> Self:
        """
        :param number: How many failures came before, as the robot is told.
        :return: The same failure at that time.
        """
        return replace(self, failure=replace(self.failure, number=number))


# %% a whole workshop


@dataclass(kw_only=True)
class StoredWorkshop:
    """
    The failures of one workshop, those of the stream and those of the exams.
    """

    seed: int
    """
    The seed of the workshop.
    """

    folder: Path
    """
    Where the files are.
    """

    @property
    def path(self) -> Path:
        """
        The finished file.
        """
        return self.folder / f"workshop_{self.seed}.json.gz"

    @property
    def draft_path(self) -> Path:
        """
        The file that grows while the simulation runs, one failure per line.
        """
        return self.folder / f"workshop_{self.seed}.jsonl"

    def load(self) -> list[StoredFailure]:
        """
        :return: Every stored failure, by number, the stream before the exams.
        """
        return [
            StoredFailure.from_json(data=data)
            for data in json.loads(gzip.decompress(self.path.read_bytes()))
        ]

    def simulate_one(self, *, number: int, is_exam: bool) -> None:
        """
        :param number: The number of the failure, which is added to the draft.
        :param is_exam: Whether it belongs to the exam.
        """
        simulated = SimulatedFailure.draw(
            workshop=Workshop(seed=self.seed), number=number, is_exam=is_exam
        )
        stored = StoredFailure.from_simulation(simulated=simulated, is_exam=is_exam)
        with self.draft_path.open("a") as file:
            file.write(json.dumps({"number": number} | stored.to_json()) + "\n")

    def simulate(self, *, wanted: list[tuple[int, bool]], workers: int) -> None:
        """
        Simulate what is missing and write the finished file.

        :param wanted: The numbers to simulate, each with whether it is for the exam.
        :param workers: How many processes to use.
        """
        done = self.read_draft()
        with ProcessPoolExecutor(workers) as pool:
            running = [
                pool.submit(self.simulate_one, number=number, is_exam=is_exam)
                for number, is_exam in wanted
                if (number, is_exam) not in done
            ]
            for finished in as_completed(running):
                finished.result()
        done = self.read_draft()
        ordered = [done[key] for key in sorted(done, key=lambda key: (key[1], key[0]))]
        self.path.write_bytes(gzip.compress(json.dumps(ordered).encode(), mtime=0))

    def read_draft(self) -> dict[tuple[int, bool], dict[str, Any]]:
        """
        :return: What the draft holds, by number and by whether it is for the exam.
        """
        if not self.draft_path.exists():
            return {}
        entries = [
            json.loads(line) for line in self.draft_path.read_text().splitlines()
        ]
        return {(entry["number"], entry["is_exam"]): entry for entry in entries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    arguments = parser.parse_args()
    StoredWorkshop(seed=arguments.seed, folder=arguments.folder).simulate(
        wanted=[(number, False) for number in range(300)]
        + [(number, True) for number in [*range(0, 200, 4), *range(200, 300)]],
        workers=arguments.workers,
    )
