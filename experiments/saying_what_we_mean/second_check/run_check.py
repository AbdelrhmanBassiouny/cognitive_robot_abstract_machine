"""
Runs the methods of the second check for room and saves a folder for each run.

PYTHONPATH=. python second_check/run_check.py <client> <model> <folder of answers> <asks
at once> <cases> <solutions> [<folder of runs>]

Cases and solutions are names with commas between, or "all"; a case ending in "+" is a
task with two changes at once. A run that has its folder is not made again.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path

from drawn_task import DrawnTask, Variant
from solving import Decision, Ledger, Scene, Solution, ThriftyModel

# %% one run


@dataclass(kw_only=True, frozen=True)
class PlannedRun:
    """
    One method on one task, once.
    """

    solution: Solution
    """
    The method.
    """

    case: str
    """
    The task, with a "+" behind it for two changes at once.
    """

    seed: int
    """
    Which repeat.
    """

    @property
    def folder_name(self) -> str:
        """
        :return: The name of its folder.
        """
        return f"{self.solution}-{self.case.replace('+', '-two')}-{self.seed}"

    @property
    def variants(self) -> list[Variant]:
        """
        :return: The versions of the task that belong to it.
        """
        if self.case.endswith("+"):
            return [Variant.TWO_CHANGES]
        return [Variant.PUBLISHED, Variant.CHECK_CHANGED, Variant.CHOICE_SETTLED]


@dataclass(kw_only=True)
class Runner:
    """
    Makes runs and saves them.
    """

    model: ThriftyModel
    """
    The language model.
    """

    folder: Path
    """
    The folder with the houses and the tasks.
    """

    target: Path
    """
    Where the runs are saved.
    """

    commit: str
    """
    The commit whose code runs.
    """

    def make(self, *, run: PlannedRun) -> str:
        """
        :param run: What to run.
        :return: What came of it, in a few words.
        """
        target = self.target / run.folder_name
        if (target / "run.json").exists():
            return "there already"
        task = run.case.removesuffix("+")
        drawn = DrawnTask.load(
            path=self.folder / "tasks" / f"{task}.json.gz",
            houses=self.folder / "houses",
        )
        ledger = Ledger(model=self.model)
        method = run.solution.method
        decisions = []
        for variant in run.variants:
            if variant in drawn.drawn:
                scene = Scene(
                    drawn=drawn, variant=variant, ledger=ledger, repeat=run.seed
                )
                decisions += method.decide(scene=scene)
        self._save_(
            run=run, target=target, drawn=drawn, ledger=ledger, decisions=decisions
        )
        wrong = sum(one.decision is not one.accepted for one in decisions)
        return f"{wrong} of {len(decisions)} decisions differ from the person's"

    def _save_(
        self,
        *,
        run: PlannedRun,
        target: Path,
        drawn: DrawnTask,
        ledger: Ledger,
        decisions: list[Decision],
    ) -> None:
        """
        :param run: What was run.
        :param target: Its folder.
        :param drawn: The task.
        :param ledger: What was asked.
        :param decisions: What was decided.
        """
        words = {True: "done", False: "not done", None: "no usable answer"}
        lines = [
            json.dumps(asdict(one) | {"decision": words[one.decision]})
            for one in decisions
        ]
        used = [
            self.folder / "tasks" / f"{drawn.task}.json.gz",
            *(
                self.folder / "houses" / f"{drawn.task}_{half}.json.gz"
                for half in (1, 2)
            ),
        ]
        states = {
            str(path.relative_to(self.folder)): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in used
        }
        files = {
            "states": ("states.json", json.dumps(states, indent=1).encode()),
            "decisions": ("decisions.jsonl", ("\n".join(lines) + "\n").encode()),
        }
        if run.solution is not Solution.KNOWS:
            asked, replied = [], []
            for mark, answer in sorted(ledger.answers.items()):
                full = asdict(answer) | {"mark": mark, "shares": ledger.shares[mark]}
                asked.append(
                    {name: full[name] for name in ("mark", "instructions", "question")}
                )
                replied.append(
                    {
                        name: value
                        for name, value in full.items()
                        if name not in ("instructions", "question")
                    }
                )
            for name, content in (("prompt", asked), ("raw_answers", replied)):
                text = json.dumps(content, ensure_ascii=False).encode()
                files[name] = (f"{name}.json.gz", gzip.compress(text, mtime=0))
        target.mkdir(parents=True, exist_ok=True)
        for name, content in files.values():
            (target / name).write_bytes(content)
        record = {
            "code_commit": self.commit,
            "solution": run.solution,
            "case": run.case,
            "seed": run.seed,
            "cost": round(ledger.million_tokens_read, 6),
            "outcome": {
                "main_variant": Variant.TWO_CHANGES
                if run.case.endswith("+")
                else drawn.main,
                "kinds": {
                    name: wish.kind
                    for name, wish in drawn.drawn.items()
                    if name in run.variants
                },
                "possible_wishes": {
                    name: len(drawn.wishes_for(variant=Variant(name)))
                    for name in drawn.drawn
                    if name in run.variants
                },
                "tokens_written": round(
                    sum(
                        answer.output_tokens / ledger.shares[mark]
                        for mark, answer in ledger.answers.items()
                    )
                ),
                "seconds": round(
                    sum(answer.seconds for answer in ledger.answers.values()), 1
                ),
            },
            "files": {
                name: {
                    "path": path,
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
                for name, (path, content) in files.items()
            },
        }
        (target / "run.json").write_text(json.dumps(record, indent=1) + "\n")


# %% all runs


def planned_runs(*, cases: list[str], solutions: list[Solution]) -> list[PlannedRun]:
    """
    :param cases: The tasks.
    :param solutions: The methods.
    :return: Every run: three repeats where a goal is written after the order, otherwise one.
    """
    repeated = {
        Solution.PYTHON,
        Solution.EQL,
        Solution.PYTHON_MEANINGS,
        Solution.EQL_MEANINGS,
        Solution.PYTHON_MEANINGS_CHOOSE,
        Solution.EQL_MEANINGS_CHOOSE,
    }
    return [
        PlannedRun(solution=solution, case=case, seed=seed)
        for case, solution in product(cases, solutions)
        for seed in range(1, 4 if solution in repeated else 2)
    ]


def main() -> None:
    """
    Makes every run asked for.
    """
    client, name, answers, at_once, cases, solutions, *rest = sys.argv[1:]
    folder = Path(__file__).resolve().parent
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=folder
    ).stdout.strip()
    runner = Runner(
        model=ThriftyModel(
            client=client, name=name, folder=Path(answers), at_once=int(at_once)
        ),
        folder=Path(rest[1]) if len(rest) > 1 else folder,
        target=Path(rest[0]) if rest else folder / "runs",
        commit=commit,
    )
    known = sorted(
        path.name.removesuffix(".json.gz")
        for path in (runner.folder / "tasks").glob("*.json.gz")
    )
    runs = planned_runs(
        cases=known if cases == "all" else cases.split(","),
        solutions=list(Solution)
        if solutions == "all"
        else [Solution(one) for one in solutions.split(",")],
    )
    with ThreadPoolExecutor(max_workers=int(at_once) + 4) as pool:
        jobs = {pool.submit(runner.make, run=run): run for run in runs}
        for number, job in enumerate(as_completed(jobs), start=1):
            print(
                number, "of", len(jobs), jobs[job].folder_name, job.result(), flush=True
            )


if __name__ == "__main__":
    main()
