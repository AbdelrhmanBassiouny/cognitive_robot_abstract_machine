"""
Carries out runs with growing knowledge and stores everything about them.
"""

from __future__ import annotations

import argparse
import gzip
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import cached_property
from hashlib import sha256
from pathlib import Path

from typing_extensions import Any

from drawing import GrowingKnowledge, KnowledgeDrawer
from faults import FaultFinder, FaultKind, differs
from forms import FormName
from keepers import Keeper, NotesKeeper, Step
from known_entries import KnownEntry
from language_model import LanguageModel
from written import PythonKeeper, RulesKeeper, WrittenKeeper

# %% one run


@dataclass(kw_only=True)
class GrowingRun:
    """
    One form of the knowledge at one size.
    """

    form: FormName
    """
    The form.
    """

    lot_number: int
    """
    The lot.
    """

    size: int
    """
    How many entries there are.
    """

    runs: Path
    """
    The folder of all runs.
    """

    model_name: str
    """
    The language model, as its command line program knows it.
    """

    most_at_once: int = 600
    """
    How many entries in words are read at once.
    """

    most_dollars: float = 5.0
    """
    When this much is spent in one run, it stops.
    """

    decisions: list[dict[str, Any]] = field(default_factory=list)
    """
    Everything that was decided, by the language model or by a program.
    """

    @property
    def case_name(self) -> str:
        """
        The lot and the size.
        """
        return f"lot_{self.lot_number}_size_{self.size}"

    def find_folder(self, *, solution: str) -> Path:
        """
        :param solution: The name of a solution.
        :return: Where its run is stored.
        """
        return self.runs / f"{solution}__{self.case_name}__1"

    @cached_property
    def drawer(self) -> KnowledgeDrawer:
        """
        What draws the entries.
        """
        return KnowledgeDrawer(lot_number=self.lot_number)

    @cached_property
    def knowledge(self) -> GrowingKnowledge:
        """
        The lot at its full size, drawn again as it was before.
        """
        return self.drawer.draw()

    @cached_property
    def entries(self) -> list[KnownEntry]:
        """
        The entries that are there at this size.
        """
        return self.knowledge.take(size=self.size)

    @cached_property
    def finder(self) -> FaultFinder:
        """
        Knows what is really wrong with the entries.
        """
        return self.knowledge.make_finder(entries=self.entries)

    @cached_property
    def keeper(self) -> Keeper:
        """
        What keeps the entries in this form.
        """
        common = {
            "language_model": LanguageModel(
                name=self.model_name, effort="medium", most_dollars=self.most_dollars
            ),
            "demand": self.knowledge.demand,
            "entries": self.entries,
        }
        if self.form is FormName.NOTES:
            return NotesKeeper(**common, most_at_once=self.most_at_once)
        # Failures the robot has met, a few of every kind among them.
        trial_failures = self.drawer.failures[:40]
        kind = {FormName.PYTHON: PythonKeeper, FormName.RULES: RulesKeeper}[self.form]
        return kind(**common, trial_failures=trial_failures)

    def note(self, *, about: str, decision: Any, because: str, **more: Any) -> None:
        """
        :param about: What the decision belongs to.
        :param decision: The decision.
        :param because: Its reason or source.
        :param more: What else is worth storing.
        """
        self.decisions.append(
            {"about": about, "decision": decision, "because": because, **more}
        )

    def find_place(self, *, name: str) -> str:
        """
        :param name: The name of an entry.
        :return: What stands there and how the try ended, for an entry of any size;
            nothing for a name that nobody has.
        """
        entry = self.by_name.get(name)
        if entry is None:
            return "unknown"
        return f"{entry.situation.kind.name} {entry.situation.ending.name}"

    @cached_property
    def by_name(self) -> dict[str, KnownEntry]:
        """
        Every entry and every newcomer.
        """
        everybody = [*self.knowledge.entries, *self.knowledge.newcomers]
        return {entry.name: entry for entry in everybody}

    # %% the steps

    def check(self) -> None:
        """
        Let the keeper find the faults, and note which of them it found.
        """
        source = (
            "a language model that read the entries"
            if isinstance(self.keeper, NotesKeeper)
            else "a program, for every possible failure, from the entries as written"
        )
        alarms = self.keeper.find_faults()
        truth = self.finder.find_all()
        for fault in self.knowledge.faults:
            meant = [
                alarm for alarm in alarms if fault.is_meant_by(alarm=alarm, truth=truth)
            ]
            self.note(
                about="fault",
                decision="found" if meant else "missed",
                because=source,
                entry=fault.entry,
                fault=fault.kind.value,
                style=self.by_name[fault.entry].style.value,
                place=self.find_place(name=fault.entry),
                is_named_rightly=any(alarm.kind is fault.kind for alarm in meant),
                is_stopped_by_guard=fault.kind is FaultKind.BREAKS_DEMAND,
            )
        seen = set()
        for alarm in alarms:
            key = (alarm.names, alarm.kind.needs_partner)
            if key in seen or any(
                fault.is_meant_by(alarm=alarm, truth=truth)
                for fault in self.knowledge.faults
            ):
                continue
            seen.add(key)
            styles = {
                self.by_name[name].style.value
                for name in alarm.names
                if name in self.by_name
            }
            self.note(
                about="false_alarm",
                decision=alarm.to_json(),
                because=source,
                place=self.find_place(name=alarm.entry),
                styles=sorted(styles),
            )

    def examine_newcomers(self) -> None:
        """
        Let the keeper check each new entry beside all others.
        """
        for newcomer in self.knowledge.newcomers:
            before = len(self.keeper.interviews)
            alarms = self.keeper.examine(newcomer=newcomer)
            truth = self.knowledge.make_finder(
                entries=[*self.entries, newcomer]
            ).find_about(name=newcomer.name)
            hits = [
                alarm
                for alarm in alarms
                if any(alarm.names == real.names for real in truth)
            ]
            self.note(
                about="newcomer",
                decision=[alarm.to_json() for alarm in alarms],
                because=newcomer.text,
                truth=[alarm.to_json() for alarm in truth],
                style=newcomer.style.value,
                is_right=bool(hits) if truth else not alarms,
                false_alarms=len(alarms) - len(hits),
                usage=self.add_up(interviews=self.keeper.interviews[before:]),
            )

    def ask(self) -> None:
        """
        Let the keeper answer the questions.
        """
        answers = self.keeper.answer(questions=self.knowledge.questions)
        for question in self.knowledge.questions:
            truth = question.find_answer(finder=self.finder)
            answer = answers.get(question.number, [])
            self.note(
                about="question",
                decision=answer,
                because=question.text,
                question_class="one failure" if question.failure else "described",
                truth=truth,
                is_right=sorted(set(answer)) == sorted(truth),
            )

    def compare_writing(self) -> None:
        """
        Note for each entry whether it was written so that it does what its words say,
        for every possible failure.
        """
        if not isinstance(self.keeper, WrittenKeeper):
            return
        for entry in self.entries:
            conditions = self.keeper.conditions.get(entry.name)
            fault = self.keeper.faults_left.get(entry.name)
            if conditions is None:
                decision = "not usable"
            elif differs(one=self.finder.conditions[entry.name], other=conditions):
                decision = "different"
            else:
                decision = "faithful"
            self.note(
                about="writing",
                decision=decision,
                because=fault or "compared for every possible failure",
                entry=entry.name,
                style=entry.style.value,
            )

    @staticmethod
    def add_up(*, interviews: list[tuple[Step, Any]]) -> dict[str, float]:
        """
        :param interviews: Some interviews.
        :return: What they cost together.
        """
        usages = [vars(interview.usage) for _, interview in interviews]
        return {
            name: round(sum(usage[name] for usage in usages), 6)
            for name in ("calls", "input_tokens", "output_tokens", "dollars", "seconds")
        }

    # %% the whole run

    def carry_out(self) -> str:
        """
        :return: What was done, in one line.
        """
        folder = self.find_folder(solution=self.form.value)
        if (folder / "run.json").exists():
            return f"{folder.name} was there already"
        self.keeper.prepare()
        self.check()
        self.compare_writing()
        self.examine_newcomers()
        self.ask()
        for step in Step:
            some = [one for one in self.keeper.interviews if one[0] is step]
            self.note(
                about="usage",
                decision=step.value,
                because="",
                **self.add_up(interviews=some),
            )
        dollars = self.keeper.language_model.usage.dollars
        if self.form is FormName.NOTES:
            guarded = [self.put_guard_behind(line=line) for line in self.decisions]
            self.store(solution="guarded_notes", decisions=guarded, dollars=0.0)
        self.store(solution=self.form.value, decisions=self.decisions, dollars=dollars)
        return f"{folder.name}: {dollars:.2f} dollars"

    @staticmethod
    def put_guard_behind(*, line: dict[str, Any]) -> dict[str, Any]:
        """
        :param line: A decision with notes.
        :return: The same with a program behind it that stops every plan the written
            demand forbids, so that such an entry can do no harm.
        """
        match line:
            case {"about": "fault", "is_stopped_by_guard": True, "decision": "missed"}:
                return line | {
                    "decision": "found",
                    "because": "the guard stops its plan where the demand forbids it",
                }
        return line

    def store(
        self, *, solution: str, decisions: list[dict[str, Any]], dollars: float
    ) -> None:
        """
        Write everything about the run.

        :param solution: The name of the solution.
        :param decisions: What it decided.
        :param dollars: What it cost.
        """
        folder = self.find_folder(solution=solution)
        folder.mkdir(parents=True, exist_ok=True)
        interviews = self.keeper.interviews
        lines = {
            "decisions": decisions,
            "states": [alarm.to_json() for alarm in self.finder.find_all()],
            "sensor_values": [
                {"question": question.number, "known": question.failure.known}
                for question in self.knowledge.questions
                if question.failure
            ],
            "prompt": [
                {
                    "about": step.value,
                    "instructions": one.instructions,
                    "question": one.question,
                }
                for step, one in interviews
            ],
            "raw_answers": [
                {
                    "about": step.value,
                    "replies": one.raw_replies,
                    "usage": vars(one.usage),
                }
                for step, one in interviews
            ],
        }
        files = {}
        for kind, some in lines.items():
            content = "".join(json.dumps(line) + "\n" for line in some).encode()
            name = f"{kind}.jsonl"
            if kind != "decisions":
                name, content = f"{name}.gz", gzip.compress(content, mtime=0)
            (folder / name).write_bytes(content)
            files[kind] = {"path": name, "sha256": sha256(content).hexdigest()}
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        found = [line for line in decisions if line["about"] == "fault"]
        description = {
            "code_commit": commit,
            "solution": solution,
            "case": self.case_name,
            "seed": 1,
            "cost": round(dollars, 4),
            "outcome": {
                "faults_found": sum(line["decision"] == "found" for line in found),
                "false_alarms": sum(
                    line["about"] == "false_alarm" for line in decisions
                ),
            },
            "files": files,
        }
        (folder / "run.json").write_text(json.dumps(description, indent=1) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--lots", type=int, nargs="+", required=True)
    parser.add_argument("--sizes", type=int, nargs="+", required=True)
    parser.add_argument("--forms", type=FormName, nargs="+", default=list(FormName))
    parser.add_argument("--most-at-once", type=int, default=600)
    parser.add_argument("--workers", type=int, default=4)
    arguments = parser.parse_args()
    every_run = [
        GrowingRun(
            form=form,
            lot_number=lot_number,
            size=size,
            runs=arguments.runs,
            model_name=arguments.model,
            most_at_once=arguments.most_at_once,
        )
        for size in arguments.sizes
        for lot_number in arguments.lots
        for form in arguments.forms
    ]
    with ProcessPoolExecutor(arguments.workers) as pool:
        for done in [pool.submit(run.carry_out) for run in every_run]:
            print(done.result(), flush=True)
