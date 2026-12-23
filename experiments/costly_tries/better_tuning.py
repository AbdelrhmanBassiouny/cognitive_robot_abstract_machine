"""
Looks at solved minus damaged once more, giving every method whichever of its two tunings
did better on the counted cases. Done after the results were known, so it only explains.

    python better_tuning.py counted
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy

from recount import judge_actions


def read_values(*, set_name: str) -> dict[tuple[str, str, str], list[int]]:
    """
    :param set_name: The start of the file names, such as ``counted``.
    :return: For every cost, price of damage and method: 1 for each solved case, -1 for each
        damaged one, 0 for the others, always in the same order of cases.
    """
    results = Path(__file__).parent / "results"
    worth = {"solved": 1, "damaged": -1, "open": 0}
    values: dict[tuple[str, str, str], list[int]] = {}
    for task in ("cup", "drawer"):
        with gzip.open(results / f"{set_name}_{task}.json.gz") as file:
            cases = json.load(file)["cases"]
        decisions = json.loads(
            (results / f"{set_name}_{task}_decisions.json").read_text()
        )
        for case in cases:
            reports = {tuple(item["sequence"]): item for item in case["reports"]}
            for aim, methods in decisions[case["case"]["identifier"]].items():
                cost, price = aim.removeprefix("cost").split("_price")
                for method, made in methods.items():
                    ending = judge_actions(
                        reports=reports, actions=made["actions"], cost=float(cost)
                    )
                    values.setdefault((cost, price, method), []).append(worth[ending])
    return values


def print_differences(*, set_name: str) -> None:
    """
    Prints solved minus damaged with the better tuning, and *source given* minus each simple
    rival in points of all cases with a 95 % range.

    :param set_name: The start of the file names, such as ``counted``.
    """
    values = read_values(set_name=set_name)
    generator = numpy.random.default_rng(1)
    for cost in sorted({cost for cost, _, _ in values}, key=float):
        better = {
            method: numpy.array(
                max((values[cost, price, method] for price in ("0", "1")), key=sum)
            )
            for method in dict.fromkeys(method for _, _, method in values)
        }
        print(f"\ncost {float(cost) / 60:g} min")
        for method, value in better.items():
            line = f"  {method:32}{value.sum():5}"
            if method in ("careful first", "fixed order", "order by symptom"):
                difference = (better["source given"] - value) * 100
                draws = generator.choice(difference, (10000, difference.size))
                low, high = numpy.percentile(draws.mean(axis=1), (2.5, 97.5))
                line += f"   source given is {difference.mean():.1f} [{low:.1f},{high:.1f}] better"
            print(line)


if __name__ == "__main__":
    print_differences(set_name=sys.argv[1])
