"""
Works out how much better than a run one could be, as a check for room.

The best possible is not what is best with hindsight, since much of what comes of a plan
is chance. It is what a learner reaches that knows every fact about the workshop which a
memory could hold, and has seen every plan carried out on all other failures.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from actions import Repair
from failures import Ending, Failure, ObjectKind, Outcome, Plan
from long_run import Entry
from stored_workshop import StoredFailure, StoredWorkshop
from workshop import Strength, Workshop

# %% the best possible


@dataclass(kw_only=True)
class InformedLearner:
    """
    Guesses what each plan counts from the measurements and from the true facts about
    the workshop.

    It is judged only on failures of parts it did not learn from.
    """

    failures: list[tuple[int, StoredFailure]]
    """
    Failures of several workshops, each with the seed of its workshop.
    """

    number_of_parts: int = 10
    """
    Into how many parts the failures are divided; each is judged by a learner that saw
    the others.
    """

    number_of_trees: int = 200
    """
    How many trees guess together.
    """

    @staticmethod
    def describe(*, seed: int, stored: StoredFailure, plan: Plan) -> list[float]:
        """
        :param seed: The seed of the workshop.
        :param stored: A failure.
        :param plan: A plan.
        :return: Everything a perfect memory would let one know, as numbers.
        """
        failure = stored.failure
        period = Workshop(seed=seed).find_period(number=stored.truth["period"])
        strength = Strength[stored.truth["strength"]]
        repairs = [repair.value in plan.value for repair in Repair]
        numbers = [
            float(failure.known.get(name, -1000.0))
            for name in Failure.__dataclass_fields__
            if name not in ("number", "kind", "colour", "ending", "plan")
        ]
        return [
            *numbers,
            float(failure.kind is ObjectKind.CUP),
            *(float(failure.ending is ending) for ending in Ending),
            float(list(Strength).index(strength)),
            float(period.first_number),
            period.equipment.wrist_camera_off,
            float(failure.kind is ObjectKind.CUP and failure.colour is period.shiny),
            *(float(repair) for repair in repairs),
        ]

    def choose(self) -> list[Plan]:
        """
        :return: The plan for each failure that promises most.
        """
        rows, counts, owners = [], [], []
        for position, (seed, stored) in enumerate(self.failures):
            for plan, outcome in stored.outcomes.items():
                rows.append(self.describe(seed=seed, stored=stored, plan=plan))
                counts.append(outcome.value)
                owners.append(position)
        rows, counts, owners = map(np.array, (rows, counts, owners))
        parts = np.random.default_rng(0).permutation(len(self.failures))
        parts = (parts % self.number_of_parts)[owners]
        guesses = np.zeros(len(rows))
        for part in range(self.number_of_parts):
            trees = ExtraTreesRegressor(
                self.number_of_trees, min_samples_leaf=3, random_state=0, n_jobs=2
            ).fit(rows[parts != part], counts[parts != part])
            guesses[parts == part] = trees.predict(rows[parts == part])
        chosen = []
        for position, (_, stored) in enumerate(self.failures):
            plans = list(stored.outcomes)
            values = guesses[owners == position]
            values[plans.index(Plan.CALL_A_PERSON)] = 0.0
            chosen.append(plans[int(np.argmax(values))])
        return chosen


# %% comparing


@dataclass(kw_only=True)
class Comparison:
    """
    The points of a solution and of the best possible on the same failures.
    """

    points: np.ndarray
    """
    What each decision of the solution counts.
    """

    best: np.ndarray
    """
    What each decision of the best possible counts.
    """

    generator: np.random.Generator = field(
        default_factory=lambda: np.random.default_rng(0)
    )
    """
    The source of the redraws.
    """

    number_of_redraws: int = 10000
    """
    From how many redraws of the failures the range is read.
    """

    @property
    def text(self) -> str:
        """
        Both, and the room between them with its 95 percent range, in points of 100
        failures.
        """
        room = self.best - self.points
        lots = self.generator.integers(
            len(room), size=(self.number_of_redraws, len(room))
        )
        low, high = np.percentile(room[lots].mean(axis=1), [2.5, 97.5])
        return (
            f"{100 * self.points.mean():6.1f} of {100 * self.best.mean():.1f}, "
            f"room {100 * room.mean():.1f} ({100 * low:.1f} to {100 * high:.1f}), "
            f"{len(room)} failures"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worlds", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", required=True)
    parser.add_argument("--logs", type=Path, required=True)
    arguments = parser.parse_args()
    failures = [
        (seed, stored)
        for seed in arguments.seeds
        for stored in StoredWorkshop(seed=seed, folder=arguments.worlds).load()
    ]
    chosen = InformedLearner(failures=failures).choose()
    best = {
        (seed, stored.is_exam, stored.failure.number): stored.outcomes[plan].value
        for (seed, stored), plan in zip(failures, chosen)
    }
    hindsight = {
        (seed, stored.is_exam, stored.failure.number): max(
            outcome.value for outcome in stored.outcomes.values()
        )
        for seed, stored in failures
    }
    for first in (0, 100, 200):
        keys = [key for key in best if key[1] and first <= key[2] < first + 100]
        print(
            f"exam failures {first}-{first + 99}: best possible "
            f"{100 * np.mean([best[key] for key in keys]):.1f}, with hindsight "
            f"{100 * np.mean([hindsight[key] for key in keys]):.1f}"
        )
    for path in sorted(arguments.logs.glob("*.jsonl")):
        seed = int(path.stem.split("_")[-2])
        entries = [json.loads(line) for line in path.read_text().splitlines()]
        exams = [entry for entry in entries if entry["entry"] == Entry.EXAM]
        for after in sorted({entry["after"] for entry in exams}):
            found = [entry for entry in exams if entry["after"] == after]
            print(
                path.stem,
                after,
                Comparison(
                    points=np.array(
                        [Outcome[entry["outcome"]].value for entry in found]
                    ),
                    best=np.array(
                        [best[seed, True, entry["number"]] for entry in found]
                    ),
                ).text,
            )
