"""
Draws the bug-fix commits the study reads, in a fixed random order.
"""

from __future__ import annotations

import random
import re
import subprocess
import sys

# %% the frame and the draw


def framed_commits(*, revision: str) -> list[str]:
    """
    :param revision: The revision whose history is read.
    :return: One line per commit in the frame, holding its hash, date and subject.
    """
    log = subprocess.run(
        [
            "git",
            "log",
            "--no-merges",
            "--date=short",
            "--name-only",
            "--format=@%H%x09%ad%x09%s",
            revision,
        ],  # fmt: skip
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    kept = []
    for entry in log.split("\n@"):
        header, *paths = entry.lstrip("@").splitlines()
        if re.search(r"\b(fix|fixes|fixed|bug)\b", header, re.IGNORECASE) and any(
            is_robot_source(path=path) for path in paths
        ):
            kept.append(header)
    return kept


def is_robot_source(*, path: str) -> bool:
    """
    :param path: A path a commit changed.
    :return: Whether it is Python source of one of the studied packages.
    """
    return (
        path.endswith(".py")
        and re.search(r"(^|/)(test|tests|doc|docs|examples|scripts)/", path) is None
        and re.search(
            r"(coraplex|pycram|giskardpy|cramph|semantic_digital_twin|semantic_world)/",
            path,
        )
        is not None
    )


if __name__ == "__main__":
    commits = sorted(framed_commits(revision=sys.argv[1]))
    random.Random(int(sys.argv[2])).shuffle(commits)
    print(f"{len(commits)} commits in the frame", file=sys.stderr)
    print("\n".join(commits))
