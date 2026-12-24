"""
Puts the tasks nobody has read yet into an order drawn by lot, for the second check for
room.

python draw_tasks.py <checks.json> <opened_tasks.jsonl> <how many>
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path


def put_in_order(*, table: dict, opened: list[dict], seed: int = 20261227) -> list[str]:
    """
    :param table: What ``count_checks.py`` found.
    :param opened: What ``open_tasks.py`` wrote.
    :param seed: The lot.
    :return: The tasks that open, are not done at the start, have a check that reads only
        the present state, and were not among the twenty read first.
    """
    opens = {row["task"] for row in opened if row["ok"] and not row["at_start"]}
    plain = {row["task"] for row in table["checks"] if not row["needs_history"]}
    tasks = sorted((opens & plain) - set(table["sample"]))
    return random.Random(seed).sample(tasks, len(tasks))


if __name__ == "__main__":
    rows = [json.loads(line) for line in Path(sys.argv[2]).read_text().splitlines()]
    order = put_in_order(table=json.loads(Path(sys.argv[1]).read_text()), opened=rows)
    print("\n".join(order[: int(sys.argv[3])]))
