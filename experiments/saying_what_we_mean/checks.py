"""
Runs a check a language model wrote, away from the program that judges it.

python checks.py < request.json
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from situation import Situation

# %% running it from outside


@dataclass(kw_only=True)
class PythonCheck:
    """
    A check written in Python.
    """

    code: str
    """
    Its source code.
    """

    @classmethod
    def from_answer(cls, text: str) -> PythonCheck:
        """
        :param text: A reply that ends in a Python code block.
        :return: The check in it, an empty one if there is none.
        """
        blocks = re.findall(r"```(?:python)?\n(.*?)```", text, flags=re.DOTALL)
        return cls(code=blocks[-1] if blocks else "")

    def decide(self, *, start: Situation, ends: list[Situation]) -> list[bool | None]:
        """
        :param start: The kitchen at the start.
        :param ends: The kitchens to decide on.
        :return: For each whether it is done, None where the check failed to run.
        """
        request = {
            "code": self.code,
            "start": start.to_json(),
            "ends": [end.to_json() for end in ends],
        }
        done = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve())],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=60,
            env={},
        )
        if done.returncode:
            return [None] * len(ends)
        return json.loads(done.stdout.splitlines()[-1])


# %% inside the separate process


def allowed_builtins() -> dict[str, object]:
    """
    :return: What a check may use: no files, no processes, no other modules.
    """
    names = """abs all any bool dict enumerate filter float int isinstance len list map max min
    next range reversed round set sorted str sum tuple zip True False None ValueError KeyError
    StopIteration Exception print""".split()
    everything = vars(sys.modules["builtins"])

    def import_module(name: str, *_: object) -> object:
        if name != "math":
            raise ImportError(name)
        return math

    return {name: everything[name] for name in names} | {"__import__": import_module}


def main() -> None:
    """
    Reads a check and kitchens, writes what the check says of each.
    """
    request = json.loads(sys.stdin.read())
    space = {"__builtins__": allowed_builtins(), "math": math}
    exec(compile(request["code"], "check", "exec"), space)
    start = Situation.from_json(request["start"])
    verdicts = []
    for end in request["ends"]:
        try:
            verdicts.append(bool(space["is_done"](start, Situation.from_json(end))))
        except Exception:
            verdicts.append(None)
    print(json.dumps(verdicts))


if __name__ == "__main__":
    main()
