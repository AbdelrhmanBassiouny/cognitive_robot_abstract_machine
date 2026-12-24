"""
Opens tasks of the benchmark once, reads their check at the start, and writes one line
for each.

python open_tasks.py <seed> <opened_tasks.jsonl> <task> [<task> ...]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from kitchen import Kitchen


def open_task(*, task: str, seed: int) -> dict[str, object]:
    """
    :param task: The benchmark's class.
    :param seed: Draws the kitchen.
    :return: What its check says once everything has come to rest.
    """
    started = time.time()
    row: dict[str, object] = {"task": task, "seed": seed, "ok": False}
    try:
        kitchen = Kitchen(task=task, seed=seed)
    except Exception as reason:
        return row | {"error": f"{type(reason).__name__}: {reason}"[:200]}
    return row | {
        "ok": True,
        "at_start": bool(kitchen.is_accepted()),
        "lang": kitchen.environment.get_ep_meta()["lang"],
        "layout": int(kitchen.environment.layout_id),
        "seconds": round(time.time() - started, 1),
    }


if __name__ == "__main__":
    with Path(sys.argv[2]).open("a") as table:
        for name in sys.argv[3:]:
            table.write(json.dumps(open_task(task=name, seed=int(sys.argv[1]))) + "\n")
            table.flush()
