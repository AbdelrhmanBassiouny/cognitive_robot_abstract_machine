"""
Looks at how much of the room comes from the hidden wish, from the runs alone.

Written after the runs, at the judge's suggestion; no hypothesis is decided by it.

python look_at_room.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from statistics import mean

from count import Count, Name, SavedRun

# %% the gap with and without a wish


def split_gap(*, count: Count, method: str, redraws: int = 4000) -> dict[str, float]:
    """
    :param count: The runs.
    :param method: A method.
    :param redraws: How often the tasks are drawn again.
    :return: How many more errors it makes than the yardstick with a hidden wish and without
        one, and what the wish adds, with the range that holds 95 % of the redrawn averages.
    """
    published = frozenset({"as published"})
    gaps = []
    for kinds in (frozenset(), published):
        own = count.errors(solution=method, kinds=kinds)
        best = count.errors(solution=Name.KNOWS_ASKED, kinds=kinds)
        gaps.append({case: own[case] - best[case] for case in own})
    added = [gaps[0][case] - gaps[1][case] for case in gaps[0]]
    dice = random.Random(1)
    drawn = sorted(mean(dice.choices(added, k=len(added))) for _ in range(redraws))
    return {
        "gap_with_a_wish": round(mean(gaps[0].values()), 4),
        "gap_without": round(mean(gaps[1].values()), 4),
        "added_by_the_wish": round(mean(added), 4),
        "low": round(drawn[round(0.025 * redraws)], 4),
        "high": round(drawn[round(0.975 * redraws) - 1], 4),
    }


if __name__ == "__main__":
    folder = Path(__file__).parent / "runs"
    everything = Count(
        runs=[
            SavedRun.load(folder=path.parent)
            for path in sorted(folder.glob("*/run.json"))
        ]
    )
    table = {
        name: split_gap(count=everything, method=name)
        for name in (Name.JUDGE, Name.LIST, Name.PYTHON, Name.EQL)
    }
    print(json.dumps(table, indent=1))
