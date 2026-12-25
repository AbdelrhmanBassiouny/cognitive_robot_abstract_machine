"""
Looks at why the methods with many possible meanings do as they do, from the runs alone.

Written after the runs, to explain a result; no hypothesis is decided by it.

python look_at_meanings.py
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import mean

from count import Name, SavedRun

# %% one run


@dataclass(kw_only=True)
class Meanings:
    """
    What became of the meanings of one run.
    """

    listed: int
    """
    How many the model wrote that run.
    """

    left: int
    """
    How many were left after the answers.
    """

    answers_contradicted: int
    """
    How many of the three answers the best of them contradict.
    """

    error: float
    """
    The error of the run.
    """

    refuses_all: bool
    """
    Whether no accepted kitchen was called done.
    """

    left_that_accept: float
    """
    On kitchens the person accepts, the share of the meanings left that accept too.
    """

    listed_that_accept: float
    """
    The same for all meanings, before any was struck out.
    """

    error_without_striking_out: float
    """
    The error if all meanings voted.
    """

    @classmethod
    def from_run(cls, run: SavedRun) -> Meanings:
        """
        :param run: A run of a method with many meanings.
        :return: What its decisions say about the version of the task that counts.
        """
        pattern = (
            r"(\d+) of the (\d+) meanings left call it done; "
            r"(\d+) of all (\d+);.*each contradicting (\d+)"
        )
        left_shares, listed_shares = [], []
        wrong: dict[bool, list[bool]] = {True: [], False: []}
        for one in run.decisions:
            if one["variant"] != run.main_variant or (
                one["accepted"] and one["has_mishap"]
            ):
                continue
            yes_left, left, yes_listed, listed, contradicted = map(
                int, re.search(pattern, one["because"]).groups()
            )
            wrong[one["accepted"]].append((yes_listed * 2 > listed) != one["accepted"])
            if one["accepted"]:
                left_shares.append(yes_left / left)
                listed_shares.append(yes_listed / listed)
        shares = run.shares(variant=run.main_variant)
        return cls(
            listed=listed,
            left=left,
            answers_contradicted=contradicted,
            error=shares["both"],
            refuses_all=shares["refused"] == 1,
            left_that_accept=mean(left_shares),
            listed_that_accept=mean(listed_shares),
            error_without_striking_out=mean(map(mean, wrong.values())),
        )


# %% all runs


def summarize(*, runs: list[Meanings]) -> dict[str, float]:
    """
    :param runs: Every run of one method.
    :return: How often no meaning fitted, and how the runs with and without one did.
    """
    fitting = [run.error for run in runs if not run.answers_contradicted]
    others = [run.error for run in runs if run.answers_contradicted]
    return {
        "runs": len(runs),
        "meanings_listed": round(mean(run.listed for run in runs), 1),
        "meanings_left": round(mean(run.left for run in runs), 1),
        "runs_in_which_no_meaning_fits_all_answers": len(others),
        "error_if_some_meaning_fits": round(mean(fitting), 4),
        "error_if_none_fits": round(mean(others), 4),
        "error_if_all_vote": round(
            mean(run.error_without_striking_out for run in runs), 4
        ),
        "share_of_all_that_accept_good_kitchens": round(
            mean(run.listed_that_accept for run in runs), 4
        ),
        "share_of_those_left_that_accept_good_kitchens": round(
            mean(run.left_that_accept for run in runs), 4
        ),
        "runs_that_refuse_every_accepted_kitchen": sum(run.refuses_all for run in runs),
    }


if __name__ == "__main__":
    folder = Path(__file__).parent / "runs"
    table = {}
    for method in (
        Name.PYTHON_MEANINGS,
        Name.EQL_MEANINGS,
        Name.PYTHON_MEANINGS_CHOOSE,
        Name.EQL_MEANINGS_CHOOSE,
    ):
        paths = sorted(folder.glob(f"{method}-*/run.json"))
        table[method] = summarize(
            runs=[
                Meanings.from_run(run=SavedRun.load(folder=path.parent))
                for path in paths
            ]
        )
    print(json.dumps(table, indent=1))
