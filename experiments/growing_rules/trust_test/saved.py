"""
What a robot had saved and met before the new entries came.
"""

from __future__ import annotations

import argparse
import gzip
import json
from dataclasses import dataclass
from pathlib import Path

from typing_extensions import Self

from episodes import Episode, Trial
from failures import Outcome, Plan
from stored_workshop import StoredFailure, StoredWorkshop

# %% one robot


@dataclass(kw_only=True)
class SavedKnowledge:
    """
    The notes of a robot, everything it has met, and the simulated workshop.
    """

    workshop: int
    """
    The seed of the workshop.
    """

    after: int
    """
    How many failures the robot has met.
    """

    notes: str
    """
    The notes it wrote itself.
    """

    episodes: list[Episode]
    """
    The failures it has met, with what it tried.
    """

    stored: list[StoredFailure]
    """
    Every failure of the workshop with what each plan leads to; only the drawing by lot
    and the counting read it.
    """

    @classmethod
    def find_path(cls, *, workshop: int, after: int) -> Path:
        """
        :param workshop: The seed of a workshop.
        :param after: How many failures the robot has met.
        :return: Where its knowledge is stored.
        """
        name = f"workshop_{workshop}_after_{after}.json.gz"
        return Path(__file__).parent / "saved" / name

    @classmethod
    def load(cls, *, workshop: int, after: int) -> Self:
        """
        :param workshop: The seed of a workshop.
        :param after: How many failures the robot has met.
        :return: Its knowledge.
        """
        path = cls.find_path(workshop=workshop, after=after)
        data = json.loads(gzip.decompress(path.read_bytes()))
        stored = [StoredFailure.from_json(data=one) for one in data["stored"]]
        failures = {
            one.failure.number: one.failure for one in stored if not one.is_exam
        }
        return cls(
            workshop=workshop,
            after=after,
            notes=data["notes"],
            episodes=[
                Episode(
                    failure=failures[number],
                    trials=[
                        Trial(plan=Plan[plan], outcome=Outcome[outcome])
                        for plan, outcome in trials
                    ],
                )
                for number, trials in enumerate(data["trials"])
            ],
            stored=stored,
        )

    @classmethod
    def store(cls, *, workshop: int, after: int, log: Path, worlds: Path) -> None:
        """
        Take the knowledge out of the log of a finished run.

        :param workshop: The seed of the workshop.
        :param after: How many failures the robot has met by then.
        :param log: The log.
        :param worlds: The folder of the simulated workshops.
        """
        entries = [json.loads(line) for line in log.read_text().splitlines()]
        trials: list[list[tuple[str, str]]] = [[] for _ in range(after)]
        for entry in entries:
            if entry["entry"] == "decision" and entry["number"] < after:
                trials[entry["number"]].append((entry["plan"], entry["outcome"]))
        [notes] = [
            entry["memory"]
            for entry in entries
            if entry["entry"] == "memory" and entry["after"] == after
        ]
        world = StoredWorkshop(seed=workshop, folder=worlds).load()
        data = {
            "notes": notes,
            "trials": trials,
            "stored": [stored.to_json() for stored in world],
        }
        path = cls.find_path(workshop=workshop, after=after)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps(data).encode(), mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workshop", type=int, required=True)
    parser.add_argument("--after", type=int, default=300)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--worlds", type=Path, required=True)
    arguments = parser.parse_args()
    SavedKnowledge.store(
        workshop=arguments.workshop,
        after=arguments.after,
        log=arguments.log,
        worlds=arguments.worlds,
    )
