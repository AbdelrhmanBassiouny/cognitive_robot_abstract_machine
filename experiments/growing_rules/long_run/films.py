"""
Simulates again what a run really carried out and stores the positions of all joints, so
that videos can be drawn from it later.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from typing_extensions import Any

from actions import Action, Probe, Report
from exceptions import RedrawnEndingDiffersError
from failures import Outcome, Plan
from long_run import Entry
from stored_workshop import StoredFailure, StoredWorkshop
from workshop import Workshop, WorkshopCase
from workshop_runs import SimulatedFailure

# %% one failure


@dataclass(kw_only=True)
class Film:
    """
    A stretch of a run.
    """

    frames: np.ndarray
    """
    The positions of all joints, one moment per row.
    """

    reports: list[Report]
    """
    What the robot perceived of each of its actions meanwhile.
    """

    def reports_to_json(self) -> list[dict[str, Any]]:
        """
        :return: The reports as plain values.
        """
        return [
            asdict(report)
            | {
                "measurements": {
                    name: float(value) for name, value in report.measurements.items()
                }
            }
            for report in self.reports
        ]


@dataclass(kw_only=True)
class FilmedFailure:
    """
    A failure that is simulated again for its films.
    """

    seed: int
    """
    The seed of its workshop.
    """

    stored: StoredFailure
    """
    What is stored of it.
    """

    plans: list[Plan]
    """
    The plans to film.
    """

    @staticmethod
    def build_name(*, seed: int, is_exam: bool, number: int) -> str:
        """
        :param seed: The seed of the workshop.
        :param is_exam: Whether the failure belongs to the exam.
        :param number: The number of the failure.
        :return: The name of its file without the ending.
        """
        kind = "exam" if is_exam else "stream"
        return f"workshop_{seed}_{kind}_{number:03d}"

    @property
    def name(self) -> str:
        """
        The name of its file without the ending.
        """
        return self.build_name(
            seed=self.seed,
            is_exam=self.stored.is_exam,
            number=self.stored.failure.number,
        )

    def find_circumstances(self) -> WorkshopCase:
        """
        :return: The drawn case behind the stored failure.
        """
        workshop, attempt = Workshop(seed=self.seed), 0
        while True:
            drawn = workshop.draw(
                number=self.stored.failure.number,
                is_exam=self.stored.is_exam,
                attempt=attempt,
            )
            if drawn.case.seed == self.stored.truth["seed"]:
                return drawn
            attempt += 1

    def film(self) -> dict[str, Film]:
        """
        :return: The first try with the tests under ``first_try``, and every plan under
            its name.
        """
        circumstances = self.find_circumstances()
        run = SimulatedFailure.start(circumstances=circumstances)
        actions = [Action(repairs=frozenset())] + [
            Action(test=probe)
            for probe in Probe.available(task=circumstances.case.task)
        ]
        reports = [run.perform(action=action) for action in actions]
        films = {"first_try": Film(frames=run.cut_film(), reports=reports)}
        moment = run.save()
        for plan in self.plans:
            run.return_to(checkpoint=moment)
            run.cut_film()
            report = run.perform(action=Action.from_label(label=plan.value))
            found = Outcome.from_report(report=report)
            if found is not self.stored.outcomes[plan]:
                raise RedrawnEndingDiffersError(
                    failure_name=self.name,
                    plan=plan,
                    counted=self.stored.outcomes[plan],
                    found=found,
                )
            films[plan.name] = Film(frames=run.cut_film(), reports=[report])
        return films

    def store(self, *, folder: Path) -> None:
        """
        :param folder: Gets one file with the frames of all films of the failure and one
            with the reports and the truth.
        """
        films = self.film()
        content = {
            "truth": self.stored.truth,
            "reports": {name: film.reports_to_json() for name, film in films.items()},
        }
        (folder / f"{self.name}.json").write_text(json.dumps(content))
        np.savez_compressed(
            folder / f"{self.name}.npz",
            **{name: film.frames for name, film in films.items()},
        )


# %% everything a folder of logs carried out


def find_carried_out(*, logs: Path, worlds: Path) -> list[FilmedFailure]:
    """
    :param logs: The folder of the logs.
    :param worlds: The folder of the simulated workshops.
    :return: Every failure with the plans that some solution carried out for it; after a
        call for a person that is none.
    """
    wanted: dict[tuple[int, bool, int], set[Plan]] = {}
    for path in sorted(logs.glob("*.jsonl")):
        seed = int(path.stem.rsplit("_", 2)[1])
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            if entry["entry"] not in (Entry.DECISION, Entry.EXAM):
                continue
            key = (seed, entry["entry"] == Entry.EXAM, entry["number"])
            carried_out = {Plan[entry["plan"]]} - {Plan.CALL_A_PERSON}
            wanted.setdefault(key, set()).update(carried_out)
    return [
        FilmedFailure(
            seed=seed,
            stored=stored,
            plans=sorted(
                wanted[seed, stored.is_exam, stored.failure.number],
                key=lambda plan: plan.name,
            ),
        )
        for seed in sorted({seed for seed, _, _ in wanted})
        for stored in StoredWorkshop(seed=seed, folder=worlds).load()
        if (seed, stored.is_exam, stored.failure.number) in wanted
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--worlds", type=Path, required=True)
    parser.add_argument("--films", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--only", nargs="*", help="names of the failures to film")
    arguments = parser.parse_args()
    arguments.films.mkdir(exist_ok=True)
    with ProcessPoolExecutor(arguments.workers) as pool:
        for finished in [
            pool.submit(filmed.store, folder=arguments.films)
            for filmed in find_carried_out(logs=arguments.logs, worlds=arguments.worlds)
            if arguments.only is None or filmed.name in arguments.only
            if not (arguments.films / f"{filmed.name}.npz").exists()
        ]:
            finished.result()
