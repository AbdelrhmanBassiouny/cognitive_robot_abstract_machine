"""
Counts solved and damaged cases again from the saved files, without any other module of this
experiment, to check ``score.py``.

    python recount.py counted
"""

from __future__ import annotations

import gzip
import json
import sys
from collections import Counter
from pathlib import Path


def judge_actions(
    *, reports: dict[tuple[str, ...], dict], actions: list[str], cost: float
) -> str:
    """
    :param reports: The saved reports of a case by the actions that led to them.
    :param actions: What a method did after the failed first try.
    :param cost: The seconds a wrong try costs on top of its own time.
    :return: Whether the case ended solved, damaged or open.
    """
    spent, tries, done = 0.0, 0, ("try:",)
    for action in actions:
        is_try = action.startswith("try:")
        if spent >= 600 or (is_try and tries == 6):
            return "open"
        done += (action,)
        report = reports[done]
        spent += report["seconds"]
        tries += is_try
        if report["damaged"]:
            return "damaged"
        if report["solved"]:
            return "solved" if spent <= 600 else "open"
        spent += cost if is_try else 0
    return "open"


def recount(*, set_name: str) -> None:
    """
    Prints solved and damaged cases of every method and cost, with the orders tuned for
    solving.

    :param set_name: The start of the file names, such as ``counted``.
    """
    results = Path(__file__).parent / "results"
    counts: Counter[tuple[str, int, str]] = Counter()
    for task in ("cup", "drawer"):
        with gzip.open(results / f"{set_name}_{task}.json.gz") as file:
            cases = json.load(file)["cases"]
        decisions = json.loads(
            (results / f"{set_name}_{task}_decisions.json").read_text()
        )
        answers_path = results / f"{set_name}_{task}_language_model.json"
        answers = json.loads(answers_path.read_text()) if answers_path.exists() else {}
        for case in cases:
            identifier = case["case"]["identifier"]
            reports = {tuple(item["sequence"]): item for item in case["reports"]}
            for aim, methods in decisions[identifier].items():
                cost, price = aim.removeprefix("cost").split("_price")
                if price != "0":
                    continue
                made = {name: item["actions"] for name, item in methods.items()}
                for name, told in answers.get(cost, {}).items():
                    made[name] = told[identifier]["actions"]
                for name, actions in made.items():
                    ending = judge_actions(
                        reports=reports, actions=actions, cost=float(cost)
                    )
                    counts[name, int(cost), ending] += 1
    costs = sorted({cost for _, cost, _ in counts})
    for name in dict.fromkeys(name for name, _, _ in counts):
        cells = [
            f"{counts[name, cost, 'solved']}/{counts[name, cost, 'damaged']}"
            for cost in costs
        ]
        print(f"{name:32}" + "".join(f"{cell:>10}" for cell in cells))


if __name__ == "__main__":
    recount(set_name=sys.argv[1])
