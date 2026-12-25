"""
Carries out one solution with one lot and stores everything about it.
"""

from __future__ import annotations

import gzip
import json
import subprocess
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from hashlib import sha256
from pathlib import Path

from typing_extensions import Any, Self

from asking import AskingStep, HeldInterview, Interviewer
from chained_lots import ChainedLot, KnowledgeSize
from chained_settings import Settings, SettingsToTry
from chained_solutions import ModelAlone, Solution
from count import SavedRun, SolutionName
from decision_lines import DecisionLine, FaultLine
from entry_languages import (
    EntryInspector,
    EntryLanguage,
    EntryTrial,
    PythonLanguage,
    RulesLanguage,
)
from failures import Failure
from krrood.adapters.json_serializer import to_json
from language_model import LanguageModel
from notes_desk import NotesGuard
from notes_solution import NotesInOrder
from recording import DecisionRecorder
from rule_engine import LoadedEngine
from written_solution import WrittenKnowledge

# %% where things are kept


@dataclass(kw_only=True)
class RunFolders:
    """
    Where runs are stored.
    """

    home: Path = field(default_factory=lambda: Path(__file__).parent)
    """
    The folder that holds all others.
    """

    @property
    def runs(self) -> Path:
        """
        The finished runs, one folder for each.
        """
        return self.home / "runs"

    @property
    def costs(self) -> Path:
        """
        What each run has cost, and the ledger.
        """
        return self.home / "costs"

    @property
    def unfinished(self) -> Path:
        """
        What was asked in runs that were not finished.
        """
        return self.home / "unfinished"

    @property
    def gate(self) -> Path:
        """
        What the gate showed.
        """
        return self.home / "gate"

    @staticmethod
    def name_run(
        *, solution: SolutionName, lot_number: int, size: KnowledgeSize
    ) -> str:
        """
        :param solution: A solution.
        :param lot_number: A lot.
        :param size: How many entries there are.
        :return: The name of the run.
        """
        return f"{solution}__lot_{lot_number}_size_{int(size)}__1"

    def start_transcript(self, *, name: str) -> Path:
        """
        :param name: The name of a run.
        :return: A new file for everything that is asked; those of earlier tries that
            were interrupted stay.
        """
        self.unfinished.mkdir(exist_ok=True)
        before = len(list(self.unfinished.glob(f"{name}__try_*.jsonl")))
        path = self.unfinished / f"{name}__try_{before + 1}.jsonl"
        path.touch()
        return path

    def keep_transcript(self, *, transcript: Path, name: str) -> None:
        """
        Put everything that was asked in a step of the gate beside its result.

        :param transcript: What :meth:`start_transcript` returned.
        :param name: The name of the step.
        """
        folder = self.gate / "asked"
        folder.mkdir(parents=True, exist_ok=True)
        content = gzip.compress(transcript.read_bytes(), mtime=0)
        (folder / f"{name}.jsonl.gz").write_bytes(content)
        transcript.unlink()


class StoredFile(StrEnum):
    """
    The files of a run.
    """

    DECISIONS = "decisions"
    """
    One line for everything that was decided.
    """

    STATES = "states"
    """
    What is really wrong, and what the solution made of the entries.
    """

    SENSOR_VALUES = "sensor_values"
    """
    What was measured in each failure.
    """

    PROMPT = "prompt"
    """
    Everything the language model was given.
    """

    RAW_ANSWERS = "raw_answers"
    """
    Everything it said.
    """

    @property
    def path(self) -> str:
        """
        The name of the file; only the decisions are not packed.
        """
        packed = "" if self is StoredFile.DECISIONS else ".gz"
        return f"{self.value}.jsonl{packed}"


class StateLine(StrEnum):
    """
    What a line of the states is about.
    """

    TRUE_FAULT = "true_fault"
    """
    Something that is really wrong.
    """

    KEPT = "kept"
    """
    What the solution made of an entry.
    """

    GUARD = "guard"
    """
    What breaks at a station, as the program behind the notes was told.
    """


# %% making a solution


@dataclass(kw_only=True)
class SolutionMaker:
    """
    Makes the solutions for one lot.
    """

    lot: ChainedLot
    """
    The lot.
    """

    language_model: LanguageModel
    """
    Who is asked.
    """

    @property
    def trial_failures(self) -> list[Failure]:
        """
        The first failure of each kind of object and ending, to try out entries.
        """
        found: dict[tuple[str, str], Failure] = {}
        for case in self.lot.drawn.cases:
            failure = case.found.failure
            found.setdefault((failure.kind.name, failure.ending.name), failure)
        return list(found.values())

    def make(
        self, *, name: SolutionName, size: KnowledgeSize, settings: Settings
    ) -> Solution:
        """
        :param name: Which solution.
        :param size: How many entries there are.
        :param settings: What was chosen for it.
        :return: The solution, before it has done anything.
        """
        common = {
            "entries": self.lot.take(size=size),
            "interviewer": Interviewer(language_model=self.language_model),
            "settings": settings,
        }
        languages: dict[SolutionName, EntryLanguage] = {
            SolutionName.PYTHON: PythonLanguage(),
            SolutionName.RULES: RulesLanguage(),
        }
        if name in languages:
            trial = EntryTrial(language=languages[name], failures=self.trial_failures)
            return WrittenKnowledge(
                **common,
                language=trial.language,
                inspector=EntryInspector(trial=trial),
            )
        return {
            SolutionName.MODEL_ALONE: ModelAlone,
            SolutionName.NOTES: NotesInOrder,
        }[name](**common)


# %% which runs count


@dataclass(kw_only=True, frozen=True)
class PlannedRun:
    """
    A solution at a size, which the plan asks for with every lot.
    """

    name: SolutionName
    """
    The solution; with the notes also those with a guard.
    """

    size: KnowledgeSize
    """
    How many entries there are.
    """

    @classmethod
    def list_all(cls) -> list[Self]:
        """
        :return: Every run with a lot, in its order. Only the notes run at the small
            size, since only the hypothesis on size needs it.
        """
        return [
            cls(name=SolutionName.NOTES, size=KnowledgeSize.SMALL),
            *(
                cls(name=name, size=KnowledgeSize.LARGE)
                for name in SettingsToTry.load().changes
            ),
        ]


# %% one run


@dataclass(kw_only=True)
class ChainedRun:
    """
    One solution with one lot at one size; with the notes also those with a guard.
    """

    maker: SolutionMaker
    """
    Makes the solution.
    """

    name: SolutionName
    """
    Which one.
    """

    size: KnowledgeSize
    """
    How many entries there are.
    """

    settings: Settings
    """
    What was chosen for the solution.
    """

    folders: RunFolders = field(default_factory=RunFolders)
    """
    Where it is stored.
    """

    @property
    def lot(self) -> ChainedLot:
        """
        The lot.
        """
        return self.maker.lot

    @cached_property
    def solution(self) -> Solution:
        """
        The solution at work.
        """
        return self.maker.make(name=self.name, size=self.size, settings=self.settings)

    @cached_property
    def recorder(self) -> DecisionRecorder:
        """
        Knows what is true.
        """
        return DecisionRecorder(lot=self.lot, size=self.size)

    def find_folder(self, *, solution: SolutionName, size: KnowledgeSize) -> Path:
        """
        :param solution: A solution.
        :param size: How many entries there are.
        :return: Where its run with this lot is stored.
        """
        return self.folders.runs / self.folders.name_run(
            solution=solution, lot_number=self.lot.lot_number, size=size
        )

    # %% the steps

    def record_only_faults(self) -> list[DecisionLine]:
        """
        :return: What became of each fault, when nothing else is done.
        """
        self.solution.prepare()
        return self.recorder.record_faults(
            alarms=self.solution.find_faults(), is_shown=self.solution.shows_answers
        )

    def record_everything(self) -> list[DecisionLine]:
        """
        :return: Everything that was decided, without the costs.
        """
        solution, recorder = self.solution, self.recorder
        is_shown = solution.shows_answers
        self.take_over_smaller()
        lines = self.record_only_faults()
        lines += recorder.record_cases(
            answers=solution.decide(cases=recorder.cases), is_shown=is_shown
        )
        lines += recorder.record_newcomers(
            examinations=solution.examine(newcomers=self.lot.newcomers),
            is_shown=is_shown,
        )
        if isinstance(solution, WrittenKnowledge):
            lines += recorder.record_writing(solution=solution)
        return lines

    def take_over_smaller(self) -> None:
        """
        Use what the run with the smaller knowledge made of its entries, so that each
        entry is sorted or written down once.
        """
        folder = self.find_folder(solution=self.name, size=KnowledgeSize.SMALL)
        path = folder / StoredFile.STATES.path
        if self.size is KnowledgeSize.SMALL or not path.exists():
            return
        lines = gzip.decompress(path.read_bytes()).decode().splitlines()
        self.solution.take_over(
            state=[
                line[StateLine.KEPT]
                for line in map(json.loads, lines)
                if StateLine.KEPT in line
            ]
        )

    # %% the whole run

    def carry_out(self) -> str:
        """
        :return: What was done, in one line.
        """
        folder = self.find_folder(solution=self.name, size=self.size)
        if (folder / "run.json").exists():
            return f"{folder.name} was there already"
        transcript = self.folders.start_transcript(name=folder.name)
        self.maker.language_model.transcript = transcript
        lines = self.record_everything()
        guard = (
            self.solution.make_guard()
            if isinstance(self.solution, NotesInOrder)
            else None
        )
        own_steps = set(AskingStep) - {AskingStep.GUARD}
        self.store(name=self.name, lines=lines, steps=own_steps, guard=None)
        if guard is not None:
            self.store(
                name=SolutionName.GUARDED_NOTES,
                lines=self.recorder.put_guard_behind(lines=lines, guard=guard),
                steps={AskingStep.GUARD},
                guard=guard,
            )
        transcript.unlink()
        dollars = self.solution.interviewer.add_up(steps=set(AskingStep)).dollars
        return f"{folder.name}: {dollars:.2f} dollars"

    # %% storing

    def store(
        self,
        *,
        name: SolutionName,
        lines: list[DecisionLine],
        steps: set[AskingStep],
        guard: NotesGuard | None,
    ) -> None:
        """
        Write everything about a run.

        :param name: The solution.
        :param lines: What it decided.
        :param steps: Which steps belong to it.
        :param guard: The program behind the notes, ``None`` for none.
        """
        folder = self.find_folder(solution=name, size=self.size)
        folder.mkdir(parents=True, exist_ok=True)
        interviewer = self.solution.interviewer
        usages = {step: interviewer.add_up(steps={step}) for step in AskingStep}
        own = {step: usage for step, usage in usages.items() if step in steps}
        decided = [*lines, *self.recorder.record_usage(usages=own)]
        held = [one for one in interviewer.held if one.step in steps]
        contents = {
            StoredFile.DECISIONS: [line.to_text() for line in decided],
            StoredFile.STATES: self.describe_states(guard=guard),
            StoredFile.SENSOR_VALUES: [
                json.dumps(
                    {
                        "failure": number,
                        "station": case.station,
                        "known": case.failure.known,
                    }
                )
                for number, case in self.recorder.cases.items()
            ],
            StoredFile.PROMPT: [self.describe_prompt(held=one) for one in held],
            StoredFile.RAW_ANSWERS: [self.describe_replies(held=one) for one in held],
        }
        files = {}
        for kind, texts in contents.items():
            content = "".join(f"{text}\n" for text in texts).encode()
            if kind is not StoredFile.DECISIONS:
                content = gzip.compress(content, mtime=0)
            (folder / kind.path).write_bytes(content)
            files[kind] = {"path": kind.path, "sha256": sha256(content).hexdigest()}
        dollars = interviewer.add_up(steps=steps).dollars
        self.store_costs(folder_name=folder.name, usages=own)
        description = {
            "code_commit": self.find_commit(),
            "engine_commit": LoadedEngine().commit,
            "solution": name,
            "case": f"lot_{self.lot.lot_number}_size_{int(self.size)}",
            "seed": 1,
            "cost": round(dollars, 6),
            "settings": self.settings.describe(),
            "outcome": self.sum_up(lines=decided),
            "files": files,
        }
        # It comes last, so that a folder that has it is complete.
        (folder / "run.json").write_text(json.dumps(description, indent=1) + "\n")

    def describe_states(self, *, guard: NotesGuard | None) -> list[str]:
        """
        :param guard: The program behind the notes, ``None`` for none.
        :return: The lines of the states.
        """
        states = [
            *(
                {StateLine.TRUE_FAULT: to_json(one)}
                for one in self.recorder.judge.everything
            ),
            *({StateLine.KEPT: one} for one in self.solution.describe_state()),
            *(
                {
                    StateLine.GUARD: station,
                    "breaks": sorted(f"{kind.name} {colour}" for kind, colour in weak),
                }
                for station, weak in (guard.weak if guard else {}).items()
            ),
        ]
        return [json.dumps(one) for one in states]

    @staticmethod
    def describe_prompt(*, held: HeldInterview) -> str:
        """
        :param held: An interview.
        :return: The line with what was given.
        """
        return json.dumps(
            {
                "about": held.step,
                "instructions": held.interview.instructions,
                "question": held.interview.question,
            }
        )

    @staticmethod
    def describe_replies(*, held: HeldInterview) -> str:
        """
        :param held: An interview.
        :return: The line with what was said.
        """
        return json.dumps(
            {
                "about": held.step,
                "replies": held.interview.raw_replies,
                "usage": vars(held.interview.usage),
            }
        )

    def store_costs(self, *, folder_name: str, usages: dict[AskingStep, Any]) -> None:
        """
        :param folder_name: The name of the run.
        :param usages: What each step needed.
        """
        self.folders.costs.mkdir(exist_ok=True)
        text = json.dumps({step: vars(one) for step, one in usages.items()}, indent=1)
        (self.folders.costs / f"{folder_name}.json").write_text(text + "\n")

    @staticmethod
    def find_commit() -> str:
        """
        :return: The commit of the code that is running.
        """
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def sum_up(self, *, lines: list[DecisionLine]) -> dict[str, Any]:
        """
        :param lines: What was decided.
        :return: The main measure and what became of the faults, in a few numbers.
        """
        run = SavedRun(
            solution=self.name,
            lot_number=self.lot.lot_number,
            size=self.size,
            dollars=0.0,
            lines=lines,
        )
        depths = sorted({one.depth for one in lines if isinstance(one, FaultLine)})
        found = run.add_up(depth=None)
        return {
            "main_measure": round(found.mark, 1),
            "faults_found": found.found,
            "false_alarms": found.false_alarms,
            "found_by_depth": {
                str(depth): run.add_up(depth=depth).found for depth in depths
            },
            "planted_by_depth": {
                str(depth): sum(run.faults[key].depth == depth for key in run.faults)
                for depth in depths
            },
        }
