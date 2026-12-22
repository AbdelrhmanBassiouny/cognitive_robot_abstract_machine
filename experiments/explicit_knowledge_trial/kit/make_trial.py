"""
Lays out the directory one solver works in.

Usage: ``python make_trial.py <clean source tree> <case> <A|B|C>``. Prints the
directory, whose name says nothing about the case or the kind of help.
"""

from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


# %% what a solver gets


class Help(StrEnum):
    """
    The kind of help a solver has besides the symptom, the trace and the code.
    """

    NONE = "A"
    """
    Nothing more.
    """
    SIMULATION = "B"
    """
    It may change the code and run the plan in simulation.
    """
    STATEMENTS = "C"
    """
    It may look up the knowledge statements.
    """


@dataclass(kw_only=True)
class Trial:
    """
    One solver working on one case with one kind of help.
    """

    case: str
    """
    The name of the case.
    """
    help_given: Help
    """
    What the solver has besides the code.
    """
    source_tree: Path
    """
    The packages without the fault.
    """
    trials_directory: Path = Path("/srv/t")
    """
    Where the directories of all trials are.
    """

    def lay_out(self) -> Path:
        """
        :return: The new directory of the trial, holding the code with the fault.
        """
        study = Path(__file__).parents[1]
        directory = self.trials_directory / secrets.token_hex(4)
        shutil.copytree(self.source_tree, directory / "code", symlinks=True)
        subprocess.run(
            ["patch", "-p1", "--no-backup-if-mismatch", "--quiet"],
            cwd=directory / "code",
            stdin=(study / "answer_key" / "faults" / f"{self.case}.patch").open(),
            check=True,
        )
        for file in (study / "cases" / self.case).glob("*.*"):
            shutil.copy(file, directory)
        shutil.copy(study / "kit" / "bench.py", directory)
        if self.help_given is Help.SIMULATION:
            shutil.copy(study / "kit" / "simulate", directory)
        if self.help_given is Help.STATEMENTS:
            shutil.copy(study / "knowledge" / "STATEMENTS.md", directory)
            shutil.copy(study / "knowledge" / "statements.jsonl", directory)
        self.level_modification_times(directory=directory)
        return directory

    @staticmethod
    def level_modification_times(*, directory: Path) -> None:
        """
        Gives everything in `directory` one modification time, so that the changed file
        does not stand out.
        """
        for path in [directory, *directory.rglob("*")]:
            os.utime(path, (0, 0), follow_symlinks=False)


if __name__ == "__main__":
    [tree, case_name, kind] = sys.argv[1:]
    print(
        Trial(case=case_name, help_given=Help(kind), source_tree=Path(tree)).lay_out()
    )
