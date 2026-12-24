"""
Computes every number of the check for room from the saved decisions.

python score.py <decisions.json.gz> <table.json>
"""

from __future__ import annotations

import gzip
import json
import random
import sys
from collections import defaultdict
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


def balanced_error(decisions: list[dict]) -> dict[str, float]:
    """
    :param decisions: The decisions of one condition.
    :return: By task, the mean of the shares wrongly accepted and wrongly rejected, mishaps
        the hidden check accepts left out.
    """
    shares: dict[str, dict[bool, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for decision in decisions:
        if not (decision["accepted"] and decision["mishaps"]):
            is_wrong = decision["verdict"] is not decision["accepted"]
            shares[decision["task"]][decision["accepted"]].append(is_wrong)
    return {
        task: mean(mean(wrong) for wrong in by_verdict.values())
        for task, by_verdict in shares.items()
    }


def name_of(condition: dict) -> str:
    """
    :param condition: A condition.
    :return: It in a few words.
    """
    form = "judge" if condition["form"].startswith("no goal") else "Python"
    extra = [", said unsure"] * condition["warned"] + [", 3 questions"] * condition.get(
        "asked", False
    )
    return f"{form}, {condition['wording'].removeprefix('only ')}{''.join(extra)}"


def main() -> None:
    """
    Reads the decisions, prints two tables and saves the numbers.
    """
    decisions = json.loads(gzip.decompress(Path(sys.argv[1]).read_bytes()))
    contested = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else {}
    decisions = [
        decision
        for decision in decisions
        if decision["state"] not in contested.get(decision["task"], [])
    ]
    groups = defaultdict(list)
    for decision in decisions:
        groups[name_of(decision["condition"])].append(decision)
    errors = {name: balanced_error(group) for name, group in groups.items()}
    rows = {
        name: score_condition(group[0]["condition"], group)
        for name, group in groups.items()
    }
    print(
        "| method | error | wrongly accepted | wrongly rejected | mishaps accepted | faultless |"
    )
    print("| --- | --- | --- | --- | --- | --- |")
    for name, row in rows.items():
        error = Rate.over_tasks({task: [value] for task, value in errors[name].items()})
        cells = [name, describe(error), describe(row.wrongly_accepted)]
        cells += [describe(row.wrongly_rejected), describe(row.accepted_mishaps)]
        print("| " + " | ".join([*cells, f"{row.faultless:.0%}"]) + " |")
    tasks = sorted({decision["task"] for decision in decisions})
    print("\nError by task\n\n| method | " + " | ".join(tasks) + " |")
    print("| --- |" + " --- |" * len(tasks))
    for name, by_task in errors.items():
        print(
            f"| {name} | " + " | ".join(f"{by_task[task]:.0%}" for task in tasks) + " |"
        )
    saved = {
        name: asdict(row) | {"error_by_task": errors[name]}
        for name, row in rows.items()
    }
    Path(sys.argv[2]).write_text(json.dumps(saved, indent=1) + "\n")


if __name__ == "__main__":
    main()
