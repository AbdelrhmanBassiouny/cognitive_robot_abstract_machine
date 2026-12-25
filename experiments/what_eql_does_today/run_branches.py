"""
Run the programs that fail on main with the engine of branches that are not merged, and
keep which of them end differently there.

python run_branches.py results/main.json branches.json <folder for the sources>     >
results/branches.json
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# %% the source code of a branch


def fetch_sources(*, commit: str, folder: Path) -> str:
    """
    :param commit: A commit of this repository.
    :param folder: Where its engine is written.
    :return: The folders with the engine, as ``PYTHONPATH``.
    """
    folder.mkdir(parents=True, exist_ok=True)
    top = _git("rev-parse", "--show-toplevel")
    archive = subprocess.run(
        ["git", "-C", top, "archive", commit, "krrood"], capture_output=True, check=True
    )
    subprocess.run(["tar", "-x", "-C", folder], input=archive.stdout, check=True)
    return ":".join(
        str(folder / "krrood" / f"krrood-{part}" / "src")
        for part in ("eql", "ormatic", "probabilistic", "planning")
        if (folder / "krrood" / f"krrood-{part}" / "src").exists()
    )


def _git(*words: str) -> str:
    """
    :param words: What git is asked.
    :return: Its answer.
    """
    return subprocess.run(
        ["git", *words], capture_output=True, text=True, check=True, cwd=HERE
    ).stdout.strip()


# %% all branches


def main() -> None:
    """
    Runs every branch and writes what ends differently.
    """
    on_main, branches, folder = (Path(name).resolve() for name in sys.argv[1:4])
    before = {one["program"]: one for one in json.loads(on_main.read_text())}
    found = []
    for number, chosen in enumerate(json.loads(branches.read_text())):
        commit = _git("rev-parse", f"origin/{chosen['branch']}")
        results = folder / f"{number}.json"
        subprocess.run(
            [
                sys.executable,
                "-W",
                "ignore",
                HERE / "run_all.py",
                results,
                "--sources",
                fetch_sources(commit=commit, folder=folder / str(number)),
                "--those-that-fail-in",
                on_main,
                "--file",
                chosen["programs"],
                "--leave-out",
                "learned_in_eql",
            ],
            check=True,
        )
        tried = json.loads(results.read_text())
        found.append(
            {
                "branch": chosen["branch"],
                "pull_request": chosen["pull_request"],
                "commit": commit[:10],
                "programs_tried": len(tried),
                "ends_differently": [
                    {
                        "program": one["program"],
                        "on_main": before[one["program"]]["outcome"],
                        "here": one["outcome"],
                        "came_out": one["came_out"][:300],
                    }
                    for one in tried
                    if (one["outcome"], one["came_out"])
                    != (
                        before[one["program"]]["outcome"],
                        before[one["program"]]["came_out"],
                    )
                ],
            }
        )
        print(json.dumps(found[-1]), file=sys.stderr, flush=True)
    print(json.dumps(found, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
