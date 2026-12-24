"""
Puts what one run left behind into a folder of its own, with a hash of every file, so
that anybody can count it again.
"""

from __future__ import annotations

import argparse
import gzip
import json
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from pathlib import Path

import numpy as np
from typing_extensions import Any

from failures import Outcome, Plan
from films import FilmedFailure
from long_run import Entry

# %% the files


class SavedFile(StrEnum):
    """
    The files in the folder of a run, by the name under which it lists them.
    """

    STATES = "states"
    """
    The positions of all joints, five moments a second.
    """

    SENSOR_VALUES = "sensor_values"
    """
    What the robot measured in every action.
    """

    DECISIONS = "decisions"
    """
    Every plan with its reason and what came of it.
    """

    MEMORIES = "memories"
    """
    What was remembered after each block.
    """

    PROMPT = "prompt"
    """
    Everything a language model was asked.
    """

    RAW_ANSWERS = "raw_answers"
    """
    Everything a language model said, in the order of the questions.
    """

    @property
    def file_name(self) -> str:
        """
        The name of the file.
        """
        match self:
            case SavedFile.STATES:
                return "states.npz"
            case SavedFile.DECISIONS:
                return "decisions.jsonl"
            case _:
                return f"{self.value}.jsonl.gz"


# %% one run


@dataclass(kw_only=True)
class RunFolder:
    """
    One finished run.
    """

    log: Path
    """
    Its log, named after the solution, the seed of the workshop and the repeat.
    """

    films: Path
    """
    The folder with the films of everything that was carried out.
    """

    runs: Path
    """
    The folder that gets the folder of the run.
    """

    frames_left_out: int = 5
    """
    Of so many frames of a film one is kept, and always the last one.
    """

    @property
    def solution(self) -> str:
        """
        The name of the solution.
        """
        return self.log.stem.rsplit("_", 2)[0]

    @property
    def seed(self) -> int:
        """
        The seed of the workshop.
        """
        return int(self.log.stem.rsplit("_", 2)[1])

    @property
    def repeat(self) -> int:
        """
        The number of the repeat.
        """
        return int(self.log.stem.rsplit("_", 2)[2])

    @property
    def folder(self) -> Path:
        """
        Where the files go.
        """
        return self.runs / self.log.stem

    def read_entries(self) -> list[dict[str, Any]]:
        """
        :return: The lines of the log.
        """
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def read_questions(self) -> list[dict[str, str]]:
        """
        :return: What a language model was asked and said, empty without one.
        """
        path = self.log.parent / "questions" / self.log.name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def write_lines(self, *, file: SavedFile, lines: list[Any]) -> None:
        """
        :param file: Which file.
        :param lines: What it holds, one value per line.
        """
        content = "".join(json.dumps(line) + "\n" for line in lines).encode()
        path = self.folder / file.file_name
        if path.suffix == ".gz":
            content = gzip.compress(content, mtime=0)
        path.write_bytes(content)

    def write_states(self, *, decisions: list[dict[str, Any]]) -> None:
        """
        Copy the first try and every plan carried out from the films, with fewer frames,
        and what was measured meanwhile.

        :param decisions: The decisions of the run.
        """
        carried_out: dict[tuple[bool, int], list[str]] = {}
        for decision in decisions:
            key = (decision["entry"] == Entry.EXAM, decision["number"])
            names = carried_out.setdefault(key, ["first_try"])
            plan = decision["decision"]
            if plan != Plan.CALL_A_PERSON.name and plan not in names:
                names.append(plan)
        states, measured = {}, []
        for (is_exam, number), names in sorted(carried_out.items()):
            failure = FilmedFailure.build_name(
                seed=self.seed, is_exam=is_exam, number=number
            )
            reports = json.loads((self.films / f"{failure}.json").read_text())
            measured.append(
                {
                    "failure": failure,
                    "reports": {name: reports["reports"][name] for name in names},
                }
            )
            with np.load(self.films / f"{failure}.npz") as film:
                for name in names:
                    frames = film[name]
                    kept = frames[:: -self.frames_left_out][::-1]
                    states[f"{failure}/{name}"] = np.round(kept, 4)
        np.savez_compressed(self.folder / SavedFile.STATES.file_name, **states)
        self.write_lines(file=SavedFile.SENSOR_VALUES, lines=measured)

    def write(self) -> None:
        """
        Write the folder.
        """
        self.folder.mkdir(parents=True)
        entries, questions = self.read_entries(), self.read_questions()
        starts = [entry for entry in entries if entry["entry"] == Entry.START]
        decisions = [
            {"entry": entry["entry"], "decision": entry["plan"]}
            | {
                name: entry[name]
                for name in entry
                if name not in ("entry", "plan", "raw_replies")
            }
            for entry in entries
            if entry["entry"] in (Entry.DECISION, Entry.EXAM)
        ]
        memories = [entry for entry in entries if entry["entry"] == Entry.MEMORY]
        self.write_lines(file=SavedFile.DECISIONS, lines=decisions)
        self.write_lines(file=SavedFile.MEMORIES, lines=memories)
        self.write_states(decisions=decisions)
        if questions:
            self.write_lines(
                file=SavedFile.PROMPT,
                lines=[
                    {name: asked[name] for name in ("instructions", "question")}
                    for asked in questions
                ],
            )
            self.write_lines(
                file=SavedFile.RAW_ANSWERS,
                lines=[asked["reply"] for asked in questions],
            )
        last_exam = [
            Outcome[decision["outcome"]].value
            for decision in decisions
            if decision["entry"] == Entry.EXAM and decision["after"] == 300
        ]
        dollars = sum(
            used["usage"]["dollars"]
            for used in [*decisions, *(memory["learned"] for memory in memories)]
            if "usage" in used
        )
        content = {
            "code_commit": starts[0]["code_commit"],
            "solution": self.solution,
            "case": f"workshop_{self.seed}",
            "seed": self.repeat,
            "cost": round(dollars, 2),
            "outcome": {"points_after_300": 100 * sum(last_exam) / len(last_exam)},
            "starts": starts,
            "files": {
                file.value: {
                    "path": file.file_name,
                    "sha256": sha256(
                        (self.folder / file.file_name).read_bytes()
                    ).hexdigest(),
                }
                for file in SavedFile
                if (self.folder / file.file_name).exists()
            },
        }
        (self.folder / "run.json").write_text(json.dumps(content, indent=1) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--films", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    arguments = parser.parse_args()
    RunFolder(log=arguments.log, films=arguments.films, runs=arguments.runs).write()
