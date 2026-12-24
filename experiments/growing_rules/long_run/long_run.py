"""
Lets a solution meet the failures of a workshop one block after another and stores every
decision.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from typing_extensions import Any

from exceptions import CannotRunError
from failures import Outcome, Plan
from language_model import LanguageModel
from solutions import (
    Decision,
    Episode,
    FactsGiven,
    LearnedTrees,
    Notes,
    Solution,
    Trial,
    WithoutMemory,
)
from stored_workshop import StoredFailure, StoredWorkshop
from workshop import Workshop
from workshop_facts import WorkshopFacts

# %% what is stored


class Entry(StrEnum):
    """
    What a line of the log is about.
    """

    START = "start"
    """
    A start of the program, with the versions of what it uses.
    """

    DECISION = "decision"
    """
    A plan chosen in the stream.
    """

    MEMORY = "memory"
    """
    What is remembered after a block.
    """

    EXAM = "exam"
    """
    A plan chosen in an exam.
    """


class SolutionName(StrEnum):
    """
    The solutions that can run.
    """

    WITHOUT_MEMORY = "without_memory"
    """
    Only the failure at hand.
    """

    NOTES = "notes"
    """
    Own notes.
    """

    LEARNED_TREES = "learned_trees"
    """
    No language model.
    """

    FACTS_GIVEN = "facts_given"
    """
    A control that is told the true facts of the last period.
    """

    BEST_POSSIBLE = "best_possible"
    """
    What knows every fact and the results of all plans on all other failures; worked out
    by ``room.py`` and not run.
    """

    def build(
        self, *, language_model: LanguageModel, seed: int, workshop: Workshop
    ) -> Solution:
        """
        :param language_model: Who decides and learns, where one does.
        :param seed: The seed of everything drawn by lot.
        :param workshop: Where it runs; only the control is told something about it.
        :return: The solution at its start.
        """
        match self:
            case SolutionName.WITHOUT_MEMORY:
                return WithoutMemory(language_model=language_model)
            case SolutionName.NOTES:
                return Notes(language_model=language_model)
            case SolutionName.LEARNED_TREES:
                return LearnedTrees(seed=seed)
            case SolutionName.FACTS_GIVEN:
                return FactsGiven(
                    language_model=language_model,
                    facts=WorkshopFacts(period=workshop.periods[-1]).text,
                )
            case SolutionName.BEST_POSSIBLE:
                raise CannotRunError(solution_name=self)


# %% the log


@dataclass(kw_only=True)
class RunLog:
    """
    The file one run of one solution in one workshop writes.
    """

    path: Path
    """
    The file; it gets one line per decision and per block.
    """

    def write(self, *, entry: Entry, **content: Any) -> None:
        """
        :param entry: What the line is about.
        :param content: What it says.
        """
        with self.path.open("a") as file:
            when = datetime.now(UTC).isoformat(timespec="seconds")
            line = {"entry": entry.value, "when": when, **content}
            file.write(json.dumps(line) + "\n")

    def write_start(self) -> None:
        """
        Store the commit, the versions of the programs and the hashes of the code and
        the prompts.
        """
        here = Path(__file__).parent
        self.write(
            entry=Entry.START,
            code_commit=subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=here,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip(),
            versions={
                name: version(name) for name in ("mujoco", "numpy", "scikit-learn")
            },
            hashes={
                path.relative_to(here).as_posix(): sha256(path.read_bytes()).hexdigest()
                for path in sorted([*here.glob("*.py"), *here.glob("prompts/*.md")])
            },
        )


# %% running


@dataclass(kw_only=True)
class LongRun:
    """
    One solution in one workshop.
    """

    solution: Solution
    """
    The solution.
    """

    workshop: list[StoredFailure]
    """
    All failures of the workshop.
    """

    log: Path
    """
    The file that gets one line per decision and per block.
    """

    number_of_failures: int = 300
    """
    How long the stream is.
    """

    block_size: int = 5
    """
    How many failures are decided before anything is learned from them.
    """

    exams: tuple[int, ...] = (10, 30, 100, 200, 300)
    """
    After how many failures there is an exam.
    """

    is_only_last_exam: bool = False
    """
    Whether the stream is left out, for a solution that learns nothing from it.
    """

    workers: int = 5
    """
    How many decisions are made at once.
    """

    episodes: list[Episode] = field(init=False, default_factory=list)
    """
    All failures that are over.
    """

    @property
    def run_log(self) -> RunLog:
        """
        What writes the :attr:`log`.
        """
        return RunLog(path=self.log)

    def run(self) -> None:
        """
        Go on from where the log ends until the last exam.
        """
        self.run_log.write_start()
        if self.is_only_last_exam:
            self.hold_exam(after=self.number_of_failures)
            return
        stream = [stored for stored in self.workshop if not stored.is_exam]
        self.pick_up()
        if len(self.episodes) in self.exams:
            self.hold_exam(after=len(self.episodes))
        while len(self.episodes) < self.number_of_failures:
            done = len(self.episodes)
            with ThreadPoolExecutor(self.workers) as pool:
                block = list(pool.map(self.meet, stream[done : done + self.block_size]))
            learned = self.solution.learn(episodes=block)
            self.episodes += block
            self.run_log.write(
                entry=Entry.MEMORY,
                after=len(self.episodes),
                memory=self.solution.memory,
                episodes=[
                    [[trial.plan.name, trial.outcome.name] for trial in episode.trials]
                    for episode in block
                ],
                learned=learned,
            )
            if len(self.episodes) in self.exams:
                self.hold_exam(after=len(self.episodes))

    def pick_up(self) -> None:
        """
        Read what an interrupted run has already done.

        Decisions of a block that was not finished stay in the log and are made again.
        """
        if not self.log.exists():
            return
        entries = [json.loads(line) for line in self.log.read_text().splitlines()]
        blocks = [entry for entry in entries if entry["entry"] == Entry.MEMORY]
        if not blocks:
            return
        stream = [stored for stored in self.workshop if not stored.is_exam]
        trials = [episode for block in blocks for episode in block["episodes"]]
        self.episodes = [
            Episode(
                failure=stored.failure,
                trials=[
                    Trial(plan=Plan[plan], outcome=Outcome[outcome])
                    for plan, outcome in episode
                ],
            )
            for stored, episode in zip(stream, trials)
        ]
        self.solution.restore(memory=blocks[-1]["memory"], episodes=self.episodes)

    def meet(self, stored: StoredFailure) -> Episode:
        """
        :param stored: A failure of the stream.
        :return: What the solution did about it.
        """
        episode = Episode(failure=stored.failure)
        while not episode.is_over:
            decision = self.solution.decide(episode=episode, is_exam=False)
            outcome = stored.outcomes[decision.plan]
            self.write_decision(
                entry=Entry.DECISION,
                number=stored.failure.number,
                number_of_try=len(episode.trials),
                decision=decision,
                outcome=outcome,
            )
            episode.trials.append(Trial(plan=decision.plan, outcome=outcome))
        return episode

    def hold_exam(self, *, after: int) -> None:
        """
        Let the solution decide once about fresh failures, without learning.

        :param after: How many failures it has met.
        """
        last_period = max(0, (after - 1) // 100) * 100
        done = set()
        if self.log.exists():
            entries = [json.loads(line) for line in self.log.read_text().splitlines()]
            done = {
                entry["number"]
                for entry in entries
                if entry["entry"] == Entry.EXAM and entry["after"] == after
            }
        exam = [
            stored
            for stored in self.workshop
            if stored.is_exam
            and last_period <= stored.failure.number < last_period + 100
            and stored.failure.number not in done
        ]

        def answer(stored: StoredFailure) -> None:
            decision = self.solution.decide(
                episode=Episode(failure=stored.renumbered(number=after).failure),
                is_exam=True,
            )
            self.write_decision(
                entry=Entry.EXAM,
                number=stored.failure.number,
                after=after,
                decision=decision,
                outcome=stored.outcomes[decision.plan],
            )

        with ThreadPoolExecutor(self.workers) as pool:
            list(pool.map(answer, exam))

    def write_decision(
        self, *, entry: Entry, decision: Decision, outcome: Outcome, **where: int
    ) -> None:
        """
        :param entry: Whether it belongs to the stream or to an exam.
        :param decision: What was decided.
        :param outcome: What came of it.
        :param where: Which failure and which try it was.
        """
        self.run_log.write(
            entry=entry,
            **where,
            plan=decision.plan.name,
            because=decision.because,
            outcome=outcome.name,
            memory_after=len(self.episodes),
            raw_replies=decision.raw_replies,
            usage=vars(decision.usage),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", type=SolutionName, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--repeat", type=int, default=0)
    parser.add_argument("--worlds", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--model", default="")
    parser.add_argument("--effort", default="medium")
    parser.add_argument("--most-dollars", type=float, default=15.0)
    parser.add_argument("--failures", type=int, default=300)
    parser.add_argument("--exams", type=int, nargs="*", default=[10, 30, 100, 200, 300])
    parser.add_argument("--only-last-exam", action="store_true")
    arguments = parser.parse_args()
    run_name = f"{arguments.solution}_{arguments.seed}_{arguments.repeat}"
    questions = arguments.logs / "questions"
    questions.mkdir(parents=True, exist_ok=True)
    LongRun(
        solution=arguments.solution.build(
            language_model=LanguageModel(
                name=arguments.model,
                effort=arguments.effort,
                most_dollars=arguments.most_dollars,
                transcript=questions / f"{run_name}.jsonl",
            ),
            seed=arguments.repeat,
            workshop=Workshop(seed=arguments.seed),
        ),
        workshop=StoredWorkshop(seed=arguments.seed, folder=arguments.worlds).load(),
        log=arguments.logs / f"{run_name}.jsonl",
        number_of_failures=arguments.failures,
        exams=tuple(arguments.exams),
        is_only_last_exam=arguments.only_last_exam,
    ).run()
