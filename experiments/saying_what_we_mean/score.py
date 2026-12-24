"""
Computes every number of the check for room from the saved decisions.

python score.py <decisions.json> <table.json>
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean

# %% rates


@dataclass(kw_only=True)
class Rate:
    """
    An average over tasks with its likely range.
    """

    value: float
    """
    The average of the tasks' own rates.
    """

    low: float
    """
    The lower end of the range that holds 95 % of the averages of redrawn tasks.
    """

    high: float
    """
    Its upper end.
    """

    tasks: int
    """
    How many tasks it rests on.
    """

    @classmethod
    def over_tasks(
        cls, wrong_by_task: dict[str, list[bool]], redraws: int = 4000
    ) -> Rate:
        """
        :param wrong_by_task: For each task, whether each decision was wrong.
        :param redraws: How often to redraw the tasks.
        :return: The rate, every task counting alike.
        """
        rates = [mean(wrong) for wrong in wrong_by_task.values() if wrong]
        dice = random.Random(1)
        drawn = sorted(mean(dice.choices(rates, k=len(rates))) for _ in range(redraws))
        return cls(
            value=mean(rates),
            low=drawn[round(0.025 * redraws)],
            high=drawn[round(0.975 * redraws) - 1],
            tasks=len(rates),
        )


@dataclass(kw_only=True)
class Row:
    """
    The result of one condition.
    """

    condition: dict
    """
    The condition.
    """

    wrongly_accepted: Rate
    """
    How often it called an end state done that the hidden check rejects.
    """

    wrongly_rejected: Rate
    """
    How often it rejected an end state the hidden check accepts, mishaps left out.
    """

    accepted_mishaps: Rate
    """
    How often it called an end state done that the hidden check accepts although a thing
    lies on the floor or a dish is upside down.
    """

    faultless: float
    """
    The share of tasks and repeats in which it decided every end state as the hidden
    check, mishaps left out.
    """

    unusable: int
    """
    How many decisions it failed to give; they count as wrong.
    """


# %% scoring


def score(decisions: Iterable[dict]) -> list[Row]:
    """
    :param decisions: The saved decisions.
    :return: One row for each condition.
    """
    groups = defaultdict(list)
    for decision in decisions:
        groups[json.dumps(decision["condition"])].append(decision)
    return [score_condition(json.loads(key), group) for key, group in groups.items()]


def score_condition(condition: dict, decisions: list[dict]) -> Row:
    """
    :param condition: The condition.
    :param decisions: Its decisions.
    :return: Its row.
    """
    accepted, rejected, mishaps = (
        defaultdict(list),
        defaultdict(list),
        defaultdict(list),
    )
    runs = defaultdict(list)
    for decision in decisions:
        task, verdict = decision["task"], decision["verdict"]
        if decision["accepted"] and decision["mishaps"]:
            mishaps[task].append(verdict is True)
            continue
        is_wrong = verdict is not decision["accepted"]
        runs[task, decision["repeat"]].append(is_wrong)
        (rejected if decision["accepted"] else accepted)[task].append(is_wrong)
    return Row(
        condition=condition,
        wrongly_accepted=Rate.over_tasks(accepted),
        wrongly_rejected=Rate.over_tasks(rejected),
        accepted_mishaps=Rate.over_tasks(mishaps),
        faultless=mean(not any(run) for run in runs.values()),
        unusable=sum(decision["verdict"] is None for decision in decisions),
    )


def describe(rate: Rate) -> str:
    """
    :param rate: A rate.
    :return: It as text.
    """
    return f"{rate.value:4.0%} ({rate.low:.0%} to {rate.high:.0%})"


if __name__ == "__main__":
    rows = score(json.loads(Path(sys.argv[1]).read_text()))
    Path(sys.argv[2]).write_text(
        json.dumps([asdict(row) for row in rows], indent=1) + "\n"
    )
    print(
        "| form | told | sentence | wrongly accepted | wrongly rejected | mishaps accepted | faultless | unusable |"
    )
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in rows:
        condition = row.condition
        cells = [
            condition["form"],
            condition["wording"],
            "yes" if condition["warned"] else "no",
        ]
        cells += [describe(row.wrongly_accepted), describe(row.wrongly_rejected)]
        cells += [
            describe(row.accepted_mishaps),
            f"{row.faultless:.0%}",
            str(row.unusable),
        ]
        print("| " + " | ".join(cells) + " |")
