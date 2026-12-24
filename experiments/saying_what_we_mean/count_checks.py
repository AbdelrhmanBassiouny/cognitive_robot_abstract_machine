"""
Reads every success check of the benchmark, sorts them by what they need, and draws the
sample.

python -I count_checks.py <the benchmark's folder> <opened_tasks.jsonl> <table.json>
"""

from __future__ import annotations

import ast
import json
import random
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(kw_only=True, frozen=True)
class CheckSource:
    """
    A task class that carries a success check of its own.
    """

    task: str
    """
    The name of the class.
    """

    file: str
    """
    Where it is, below the folder of the kitchen tasks.
    """

    needs_history: bool
    """
    Whether the check counts or remembers something, so that one end state is not
    enough.
    """

    needs_gripper_away: bool
    """
    Whether it also wants the robot's hand away from something.
    """

    @classmethod
    def from_class(cls, *, definition: ast.ClassDef, file: str) -> CheckSource | None:
        """
        :param definition: A class of the benchmark.
        :param file: Where it is.
        :return: What its check needs, None if it has none of its own.
        """
        methods = {
            method.name: ast.unparse(method)
            for method in definition.body
            if isinstance(method, ast.FunctionDef)
        }
        check = methods.get("_check_success")
        if check is None:
            return None
        remembers = re.search(
            r"self\.\w+ *(\+=|-=)|self\.\w+ = |sim\.data\.time|timestep", check
        )
        return cls(
            task=definition.name,
            file=file,
            needs_history=bool(remembers) or "update_state" in methods,
            needs_gripper_away="obj_far" in check or "gripper_fxtr_far" in check,
        )


def read_checks(benchmark: Path) -> list[CheckSource]:
    """
    :param benchmark: The folder of the benchmark's package.
    :return: Every class with a check of its own.
    """
    root = benchmark / "environments" / "kitchen"
    found = [
        CheckSource.from_class(definition=definition, file=str(path.relative_to(root)))
        for path in sorted(root.rglob("*.py"))
        if path.name not in ("__init__.py", "kitchen.py")
        for definition in ast.parse(path.read_text()).body
        if isinstance(definition, ast.ClassDef)
    ]
    return [check for check in found if check is not None]


def draw_sample(
    checks: list[CheckSource], *, size: int = 20, seed: int = 20261224
) -> list[str]:
    """
    :param checks: The checks to draw from.
    :param size: How many.
    :param seed: The lot.
    :return: The names of the tasks drawn.
    """
    return random.Random(seed).sample(sorted(check.task for check in checks), size)


if __name__ == "__main__":
    checks = read_checks(Path(sys.argv[1]))
    opened = [json.loads(line) for line in Path(sys.argv[2]).read_text().splitlines()]
    opens = {row["task"] for row in opened if row["ok"]}
    table = {
        "classes with a check of their own": len(checks),
        "by group": Counter(check.file.split("/")[0] for check in checks),
        "read only the present state": sum(not check.needs_history for check in checks),
        "need history": sum(check.needs_history for check in checks),
        "also want the hand away": sum(check.needs_gripper_away for check in checks),
        "different tasks tried here": len({row["task"] for row in opened}),
        "different tasks that opened": len(opens),
        "already done at the start": [
            row["task"] for row in opened if row.get("at_start")
        ],
        "open and read only the present state": len(
            {check.task for check in checks if not check.needs_history} & opens
        ),
        "sample": draw_sample(checks),
        "checks": [asdict(check) for check in checks],
    }
    Path(sys.argv[3]).write_text(json.dumps(table, indent=1) + "\n")
    print({name: value for name, value in table.items() if name != "checks"})
