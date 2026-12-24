"""
Simulates again what a run really carried out and stores the positions of all joints, so
that videos can be drawn from it later.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from actions import Action, Probe
from exceptions import RedrawnEndingDiffersError
from failures import Outcome, Plan
from long_run import Entry
from stored_workshop import StoredFailure, StoredWorkshop
from workshop import Workshop, WorkshopCase
from workshop_runs import SimulatedFailure

# %% one failure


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

    @property
    def name(self) -> str:
        """
        The name of its file without the ending.
        """
        kind = "exam" if self.stored.is_exam else "stream"
        return f"workshop_{self.seed}_{kind}_{self.stored.failure.number:03d}"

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

    def film(self) -> dict[str, np.ndarray]:
        """
        :return: The first try with the tests under ``first_try``, and every plan under
            its name.
        """
        circumstances = self.find_circumstances()
        run = SimulatedFailure.start(circumstances=circumstances)
        run.perform(action=Action(repairs=frozenset()))
        for probe in Probe.available(task=circumstances.case.task):
            run.perform(action=Action(test=probe))
        films = {"first_try": run.cut_film()}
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
            films[plan.name] = run.cut_film()
        return films

    def store(self, *, folder: Path) -> None:
        """
        :param folder: Gets one compressed file with all films of the failure.
        """
        np.savez_compressed(folder / f"{self.name}.npz", **self.film())


# %% everything a folder of logs carried out


def find_carried_out(*, logs: Path, worlds: Path) -> list[FilmedFailure]:
    """
    :param logs: The folder of the logs.
    :param worlds: The folder of the simulated workshops.
    :return: Every failure with the plans that some solution chose for it.
    """
    wanted: dict[tuple[int, bool, int], set[Plan]] = {}
    for path in sorted(logs.glob("*.jsonl")):
        seed = int(path.stem.rsplit("_", 2)[1])
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            if entry["entry"] == Entry.MEMORY or entry["plan"] == "CALL_A_PERSON":
                continue
            key = (seed, entry["entry"] == Entry.EXAM, entry["number"])
            wanted.setdefault(key, set()).add(Plan[entry["plan"]])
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
    arguments = parser.parse_args()
    arguments.films.mkdir(exist_ok=True)
    with ProcessPoolExecutor(arguments.workers) as pool:
        for finished in [
            pool.submit(filmed.store, folder=arguments.films)
            for filmed in find_carried_out(logs=arguments.logs, worlds=arguments.worlds)
            if not (arguments.films / f"{filmed.name}.npz").exists()
        ]:
            finished.result()
