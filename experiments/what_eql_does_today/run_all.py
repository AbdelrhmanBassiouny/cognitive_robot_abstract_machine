"""
Run every small program, each in a process of its own, and keep what came out.

python run_all.py results/main.json
python run_all.py results/pull_request_721.json --sources <path>/krrood-eql/src
    --those-that-fail-in results/main.json
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Outcome(StrEnum):
    """
    How a program ended.
    """

    AS_EXPECTED = "as expected"
    """
    It gave what a reader expects.
    """

    DIFFERENT = "different"
    """
    It gave something else, without any warning.
    """

    STOPPED = "stopped"
    """
    It ended with an error.
    """

    TOO_LONG = "too long"
    """
    It was still running when its time was up.
    """


@dataclass(kw_only=True)
class ProgramResult:
    """
    What came of one program.
    """

    program: str
    """
    Its file and name.
    """

    outcome: Outcome
    """
    How it ended.
    """

    should_be: str = ""
    """
    What a reader expects.
    """

    came_out: str = ""
    """
    What it gave, or the error.
    """

    detail: str = ""
    """
    More of what it gave.
    """

    judged_by_a_person: bool = False
    """
    Whether somebody read the outcome instead of a program comparing it.
    """

    seconds: float | None = None
    """
    How long it took without loading.
    """


@dataclass(kw_only=True)
class ProgramRunner:
    """
    Runs programs with one version of the engine.
    """

    sources: str
    """
    Folders with source code that come before the installed ones, as ``PYTHONPATH``.
    """

    seconds_allowed: int = 100
    """
    How long one program may take.
    """

    longest_text: int = 1200
    """
    How much of an answer is kept, in letters.
    """

    def programs(self) -> list[str]:
        """
        :return: Every program: the functions of the files that return a ``Shown``.
        """
        return [
            f"{file.stem}.{node.name}"
            for file in sorted((HERE / "programs").glob("*.py"))
            for node in ast.parse(file.read_text()).body
            if isinstance(node, ast.FunctionDef)
            and node.returns is not None
            and ast.unparse(node.returns) == "Shown"
            and not node.name.startswith("_")
        ]

    def run(self, program: str) -> ProgramResult:
        """
        :param program: Its file and name.
        :return: What came of it.
        """
        try:
            done = subprocess.run(
                [
                    sys.executable,
                    "-W",
                    "ignore",
                    str(HERE / "run_program.py"),
                    *program.split("."),
                ],
                capture_output=True,
                text=True,
                timeout=self.seconds_allowed,
                cwd=HERE,
                env={**os.environ, "PYTHONPATH": self.sources, "PYTHONHASHSEED": "0"},
            )
        except subprocess.TimeoutExpired:
            return ProgramResult(program=program, outcome=Outcome.TOO_LONG)
        if done.returncode:
            return ProgramResult(
                program=program,
                outcome=Outcome.STOPPED,
                came_out=_error_in(text=done.stderr)[: self.longest_text],
            )
        shown = json.loads(done.stdout.splitlines()[-1])
        return ProgramResult(
            program=program,
            outcome=(
                Outcome.AS_EXPECTED if shown["as_expected"] else Outcome.DIFFERENT
            ),
            should_be=shown["should_be"][: self.longest_text],
            came_out=shown["came_out"][: self.longest_text],
            detail=(shown["detail"] or "")[: self.longest_text],
            judged_by_a_person=shown["judged"],
            seconds=shown["seconds"],
        )


def _error_in(*, text: str) -> str:
    """
    :param text: What a program that stopped wrote.
    :return: The name of the error and what it says.
    """
    lines = text.strip().splitlines()
    starts = [
        number
        for number, line in enumerate(lines)
        if re.match(r"[\w.]+: ", line) and not line.startswith("Suggestion")
    ]
    message = " ".join(
        line.strip() for line in lines[starts[-1] if starts else -1 :] if line.strip()
    )
    return re.sub(r" at 0x[0-9a-f]+", "", message).replace(str(HERE), ".")


def main() -> None:
    """
    Reads what to run, runs it and writes the results.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--sources", default="")
    parser.add_argument("--those-that-fail-in", type=Path)
    parser.add_argument("--file", default="")
    parser.add_argument("--leave-out", default="nothing")
    chosen = parser.parse_args()
    runner = ProgramRunner(sources=chosen.sources)
    programs = [
        one
        for one in runner.programs()
        if one.startswith(chosen.file) and not one.startswith(chosen.leave_out)
    ]
    if chosen.those_that_fail_in:
        earlier = json.loads(chosen.those_that_fail_in.read_text())
        failed = {
            one["program"]
            for one in earlier
            if one["outcome"] != Outcome.AS_EXPECTED and not one["judged_by_a_person"]
        }
        programs = [one for one in programs if one in failed]
    with ThreadPoolExecutor(4) as workers:
        results = [asdict(one) for one in workers.map(runner.run, programs)]
    chosen.results.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
