"""
Prices the saved runs again as if nothing had been read before, because a repeated text
costs less and the runs did not profit from that evenly.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from count import SavedRuns, SolutionName

# %% prices


@dataclass(kw_only=True, frozen=True)
class PriceList:
    """
    Dollars for a million tokens when no text is read a second time.
    """

    name: str
    """
    What it assumes.
    """

    read: float
    """
    For a token that is read.
    """

    written: float = 10.0
    """
    For a token that is written.
    """

    def find_price(self, *, usage: dict[str, float]) -> float:
        """
        :param usage: The tokens of one step.
        :return: What they cost in dollars.
        """
        tokens = (
            self.read * usage["input_tokens"] + self.written * usage["output_tokens"]
        )
        return tokens / 1e6


# %% comparing


def compare(*, saved: SavedRuns, prices: PriceList, other: SolutionName) -> dict:
    """
    :param saved: All runs.
    :param prices: The prices.
    :param other: Python or the rules.
    :return: At the largest size, how many times as much the notes cost, and after how
        many new entries the other one has made up for its first check.
    """
    notes, written = (
        {
            step: prices.find_price(usage=usage)
            for step, usage in saved.describe_usage(
                solution=solution, size=saved.sizes[-1]
            ).items()
        }
        for solution in (SolutionName.NOTES, other)
    )
    first_check = "first_check_with_preparation"
    saving = notes["one_new_entry"] - written["one_new_entry"]
    return {
        "prices": prices.name,
        "other": other.value,
        "new_entry_ratio": round(notes["one_new_entry"] / written["one_new_entry"], 1),
        "questions_ratio": round(notes["all_questions"] / written["all_questions"], 1),
        "first_check": {
            "notes": round(notes[first_check], 2),
            other.value: round(written[first_check], 2),
        },
        "one_new_entry": {
            "notes": round(notes["one_new_entry"], 4),
            other.value: round(written["one_new_entry"], 4),
        },
        "pays_off_after": round(
            (written[first_check] - notes[first_check]) / saving, 1
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=Path(__file__).parent / "runs")
    every_run = SavedRuns(folder=parser.parse_args().runs)
    for price_list in (
        PriceList(name="stored for reading again, never read again", read=4.0),
        PriceList(name="read once", read=2.0),
    ):
        for solution in (SolutionName.PYTHON, SolutionName.RULES):
            print(
                json.dumps(compare(saved=every_run, prices=price_list, other=solution))
            )
