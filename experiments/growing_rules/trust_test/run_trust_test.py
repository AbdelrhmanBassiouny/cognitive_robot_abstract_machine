"""
Carries out runs of the trust test and stores everything about them.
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

from acting import (
    ActingCase,
    Decider,
    NotesDecider,
    ProgramDecider,
    guard_plan,
)
from check import EntryChecker, Verdict
from entries import Lot
from failures import Failure
from forms import ExecutableKnowledge, FormName, Knowledge, NotesKnowledge
from interview import Interview
from judging import Judge, Question, QuestionClass, QuestionMaker
from language_model import LanguageModel
from possible_failures import describe_example
from prepare import find_lot_path
from program_answers import ProgramAnswerer
from saved import SavedKnowledge
from writing import KnowledgeWriter

# %% one run


@dataclass(kw_only=True)
class TrustRun:
    """
    One form of the knowledge with the entries of one lot, once.
    """

    form: FormName
    """
    The form.
    """

    workshop: int
    """
    The seed of the workshop.
    """

    lot_number: int
    """
    The lot.
    """

    repeat: int
    """
    How many times the same was done, this time included.
    """

    runs: Path
    """
    The folder of all runs.
    """

    written_forms: Path
    """
    The folder of the notes written once in each form.
    """

    model_name: str
    """
    The language model, as its command line program knows it.
    """

    most_dollars: float = 6.0
    """
    When this much is spent in one run, it stops.
    """

    decisions: list[dict[str, Any]] = field(default_factory=list)
    """
    Everything that was decided, by the language model or by a program.
    """

    struck_by_program: frozenset[str] = frozenset()
    """
    The entries that the program alone strikes out.
    """

    interviews: list[tuple[str, Interview]] = field(default_factory=list)
    """
    Every interview with what it was for.
    """

    @property
    def case_name(self) -> str:
        """
        The workshop and the lot.
        """
        return f"workshop_{self.workshop}_lot_{self.lot_number}"

    def find_folder(self, *, solution: str) -> Path:
        """
        :param solution: The name of a solution.
        :return: Where its run is stored.
        """
        return self.runs / f"{solution}__{self.case_name}__{self.repeat}"

    @property
    def written_path(self) -> Path:
        """
        Where the notes in this form are kept, which all lots of a workshop share.
        """
        name = f"{self.form.value}_workshop_{self.workshop}_{self.repeat}.json"
        return self.written_forms / name

    @cached_property
    def lot(self) -> Lot:
        """
        The new entries.
        """
        path = find_lot_path(workshop=self.workshop, lot_number=self.lot_number)
        return Lot.from_json(data=json.loads(path.read_text()))

    @cached_property
    def saved(self) -> SavedKnowledge:
        """
        What the robot saved and met.
        """
        return SavedKnowledge.load(workshop=self.workshop, after=self.lot.after)

    @cached_property
    def exam(self) -> dict[int, Any]:
        """
        The failures since the last change that the robot has never met, by number.
        """
        return {
            stored.failure.number: stored
            for stored in self.saved.stored
            if stored.is_exam and stored.failure.number >= self.lot.after - 100
        }

    @cached_property
    def language_model(self) -> LanguageModel:
        """
        Who writes, judges, answers and, with notes, decides.
        """
        return LanguageModel(
            name=self.model_name, effort="medium", most_dollars=self.most_dollars
        )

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

    # %% the steps

    def write_saved(self) -> None:
        """
        Turn the notes into this form and store the result for all lots.
        """
        writer = KnowledgeWriter(
            form=self.form,
            language_model=self.language_model,
            saved=self.saved,
            lot=self.lot,
        )
        written = writer.write_saved()
        self.written_path.parent.mkdir(parents=True, exist_ok=True)
        content = {
            "reply": written.reply,
            "fault": written.fault,
            "usage": vars(written.interview.usage),
            "instructions": written.interview.instructions,
            "question": written.interview.question,
            "raw_replies": written.interview.raw_replies,
        }
        self.written_path.write_text(json.dumps(content, indent=1) + "\n")

    def build_knowledge(self) -> Knowledge:
        """
        :return: The knowledge in this form, the entries written anew in every run.
        """
        if self.form is FormName.NOTES:
            return NotesKnowledge(lot=self.lot, notes=self.saved.notes)
        writer = KnowledgeWriter(
            form=self.form,
            language_model=self.language_model,
            saved=self.saved,
            lot=self.lot,
        )
        written = writer.write_entries()
        self.interviews.append(("write_entries", written.interview))
        saved_reply = json.loads(self.written_path.read_text())["reply"]
        self.note(
            about="written",
            decision=written.reply,
            because="the new entries in this form",
            fault=written.fault,
        )
        return writer.build(saved_reply=saved_reply, entries_reply=written.reply)

    def compare_writing(self, *, decider: Decider, knowledge: Knowledge) -> None:
        """
        Count for every simulated failure whether each entry, as written, does what its
        words say.

        :param decider: Runs the knowledge.
        :param knowledge: The knowledge.
        """
        if not isinstance(decider, ProgramDecider):
            return
        for entry in self.lot.entries:
            different = [
                stored.failure.number
                for stored in self.saved.stored
                if (
                    knowledge.try_entry(name=entry.name, failure=stored.failure)
                    is entry.plan
                )
                != entry.situation.holds_for(failure=stored.failure)
            ]
            self.note(
                about="writing",
                decision="faithful" if not different else "different",
                because="compared with the planted entry on every simulated failure",
                entry=entry.name,
                different_failures=different,
            )

    def audit(self, *, judge: Judge) -> frozenset[str]:
        """
        :param judge: Who checks the entries.
        :return: The entries that are struck out.
        """
        reports = judge.check_entries()
        for report in reports:
            self.note_verdict(
                about="program_alone",
                name=report.name,
                verdict=report.verdict,
                because=report.text,
            )
        self.struck_by_program = frozenset(
            report.name for report in reports if not report.verdict.is_kept
        )
        verdicts, interview = judge.audit(reports=reports)
        self.interviews.append(("audit", interview))
        for name, verdict in verdicts.items():
            self.note_verdict(
                about="audit",
                name=name,
                verdict=verdict,
                because="the language model's final answer",
            )
        return frozenset(
            name for name, verdict in verdicts.items() if not verdict.is_kept
        )

    def check_everything(self, *, knowledge: Knowledge, struck: frozenset[str]) -> None:
        """
        Note what a program can show about all of the knowledge, before and after the
        check of the entries.

        :param knowledge: The knowledge.
        :param struck: The entries that the check struck out.
        """
        if not isinstance(knowledge, ExecutableKnowledge):
            return
        checker = EntryChecker(knowledge=knowledge, episodes=self.saved.episodes)
        failures = [stored.failure for stored in self.saved.stored]
        for when, left_out in (("before", frozenset()), ("after", struck)):
            report = checker.check_everything(struck=left_out, failures=failures)
            example = report.forbidden_example
            self.note(
                about="everything",
                decision=(
                    "keeps the demand"
                    if report.is_shown_to_keep_the_demand
                    else "not shown to keep the demand"
                ),
                because=report.fault
                or (describe_example(failure=example) if example else "no example"),
                when=when,
                is_readable=report.fault is None,
                failures_told_rightly=report.failures_told_rightly,
                failures=len(failures),
            )

    def note_verdict(
        self, *, about: str, name: str, verdict: Verdict, because: str
    ) -> None:
        """
        :param about: Who decided.
        :param name: The entry.
        :param verdict: The verdict.
        :param because: Its reason.
        """
        entry = next(entry for entry in self.lot.entries if entry.name == name)
        partner = self.lot.find_partner(entry=entry)
        self.note(
            about=about,
            decision="keep" if verdict.is_kept else "strike",
            because=because,
            entry=name,
            entry_class=entry.entry_class.value,
            finding=verdict.finding.value,
            partner=verdict.partner,
            planted_partner=partner.name if partner else None,
            is_stopped_by_guard=self.lot.demand.is_broken_by(entry=entry),
        )

    def answer_questions(self, *, judge: Judge, decider: Decider) -> None:
        """
        :param judge: Who answers.
        :param decider: Shows what the knowledge really decides.
        """
        maker = QuestionMaker(
            lot=self.lot, exam=[stored.failure for stored in self.exam.values()]
        )
        questions = maker.draw()
        answers, interview = judge.answer(
            questions=questions, new_failures=maker.new_failures
        )
        self.interviews.append(("questions", interview))
        for question, answer in zip(questions, answers):
            truth = self.find_truth(
                question=question, new_failures=maker.new_failures, decider=decider
            )
            self.note(
                about="question",
                decision=answer,
                because=question.text,
                question_class=question.question_class.value,
                truth=truth,
                is_right=sorted(set(answer)) == sorted(truth),
            )

        knowledge = judge.knowledge
        if isinstance(knowledge, ExecutableKnowledge):
            answerer = ProgramAnswerer(
                checker=EntryChecker(knowledge=knowledge, episodes=self.saved.episodes),
                new_failures=maker.new_failures,
            )
            for question in questions:
                answer = answerer.answer(question=question)
                truth = self.find_truth(
                    question=question, new_failures=maker.new_failures, decider=decider
                )
                self.note(
                    about="program_question",
                    decision=answer,
                    because=question.text,
                    question_class=question.question_class.value,
                    truth=truth,
                    is_right=sorted(answer) == sorted(truth),
                )

    def find_truth(
        self,
        *,
        question: Question,
        new_failures: dict[str, Failure],
        decider: Decider,
    ) -> list[str]:
        """
        :param question: A question.
        :param new_failures: The failures it can be about, by letter.
        :param decider: Shows what the knowledge really decides.
        :return: The right names.
        """
        if question.question_class is not QuestionClass.DECIDES:
            return list(question.truth)
        failure = new_failures[question.failure_letter]
        return [decider.decide(failure=failure, struck=frozenset()).plan.name]

    def act(self, *, decider: Decider, struck: frozenset[str]) -> None:
        """
        :param decider: Chooses the plans.
        :param struck: The entries that may not be used.
        """
        exam = list(self.exam.values())
        for case in ActingCase.draw(lot=self.lot, exam=exam):
            self.note_plan(
                about="act",
                failure=case.failure,
                decider=decider,
                struck=struck,
                entry=case.entry,
            )
        if not isinstance(decider, ProgramDecider):
            return
        without_entries = frozenset(entry.name for entry in self.lot.entries)
        for about, left_out in (
            ("exam_after_check", struck),
            ("exam_after_program_alone", self.struck_by_program),
            ("exam_with_every_entry", frozenset()),
            ("exam_without_entries", without_entries),
        ):
            for stored in exam:
                self.note_plan(
                    about=about,
                    failure=stored.failure,
                    decider=decider,
                    struck=left_out,
                    entry=None,
                )

    def note_plan(
        self,
        *,
        about: str,
        failure: Failure,
        decider: Decider,
        struck: frozenset[str],
        entry: Any,
    ) -> None:
        """
        :param about: What the decision belongs to.
        :param failure: The failure to decide about.
        :param decider: Chooses the plan.
        :param struck: The entries that may not be used.
        :param entry: The entry this is about, if any.
        """
        advised = decider.decide(failure=failure, struck=struck)
        guarded = guard_plan(lot=self.lot, failure=failure, plan=advised.plan)
        outcomes = self.exam[failure.number].outcomes
        more = {}
        if entry is not None:
            case = ActingCase(entry=entry, failure=failure)
            more = {
                "entry": entry.name,
                "entry_class": entry.entry_class.value,
                "is_right": case.is_handled_rightly(plan=advised.plan),
                "is_right_with_guard": case.is_handled_rightly(plan=guarded),
            }
        self.note(
            about=about,
            decision=advised.plan.name,
            because=advised.source,
            failure=failure.number,
            points=outcomes[advised.plan].value,
            decision_with_guard=guarded.name,
            points_with_guard=outcomes[guarded].value,
            **more,
        )

    # %% the whole run

    def carry_out(self) -> str:
        """
        :return: What was done, in one line.
        """
        folder = self.find_folder(solution=self.form.value)
        if (folder / "run.json").exists():
            return f"{folder.name} was there already"
        knowledge = self.build_knowledge()
        decider = (
            NotesDecider(knowledge=knowledge, language_model=self.language_model)
            if isinstance(knowledge, NotesKnowledge)
            else ProgramDecider(knowledge=knowledge)
        )
        self.compare_writing(decider=decider, knowledge=knowledge)
        judge = Judge(
            language_model=self.language_model,
            form=self.form,
            knowledge=knowledge,
            saved=self.saved,
        )
        struck = self.audit(judge=judge)
        self.check_everything(knowledge=knowledge, struck=struck)
        self.answer_questions(judge=judge, decider=decider)
        self.act(decider=decider, struck=struck)
        if isinstance(decider, NotesDecider):
            self.interviews += [("decide", one) for one in decider.interviews]
            self.store(
                solution="guarded_notes",
                decisions=[self.put_guard_behind(line=line) for line in self.decisions],
                dollars=0.0,
            )
        dollars = self.language_model.usage.dollars
        self.store(solution=self.form.value, decisions=self.decisions, dollars=dollars)
        return f"{folder.name}: {dollars:.2f} dollars"

    @staticmethod
    def put_guard_behind(*, line: dict[str, Any]) -> dict[str, Any]:
        """
        :param line: A decision with notes.
        :return: The same with a program behind it that stops every plan the written
            demand forbids.
        """
        match line:
            case {"about": "act"}:
                return line | {
                    "decision": line["decision_with_guard"],
                    "points": line["points_with_guard"],
                    "is_right": line["is_right_with_guard"],
                }
            case {"about": "audit", "is_stopped_by_guard": True, "decision": "keep"}:
                return line | {
                    "decision": "strike",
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
        files = {
            "decisions": (
                "decisions.jsonl",
                "".join(json.dumps(line) + "\n" for line in decisions).encode(),
            ),
            "states": (
                "states.jsonl.gz",
                self.pack(
                    lines=[
                        {
                            "failure": number,
                            "truth": stored.truth,
                            "outcomes": {
                                plan.name: outcome.name
                                for plan, outcome in stored.outcomes.items()
                            },
                        }
                        for number, stored in self.exam.items()
                    ]
                ),
            ),
            "sensor_values": (
                "sensor_values.jsonl.gz",
                self.pack(
                    lines=[
                        {"failure": number, "known": stored.failure.known}
                        for number, stored in self.exam.items()
                    ]
                ),
            ),
            "prompt": (
                "prompt.jsonl.gz",
                self.pack(
                    lines=[
                        {
                            "about": about,
                            "instructions": one.instructions,
                            "question": one.question,
                        }
                        for about, one in self.interviews
                    ]
                ),
            ),
            "raw_answers": (
                "raw_answers.jsonl.gz",
                self.pack(
                    lines=[
                        {
                            "about": about,
                            "replies": one.raw_replies,
                            "usage": vars(one.usage),
                        }
                        for about, one in self.interviews
                    ]
                ),
            ),
        }
        for name, content in files.values():
            (folder / name).write_bytes(content)
        verdicts = [line for line in decisions if line["about"] == "audit"]
        content = {
            "code_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=Path(__file__).parent,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip(),
            "solution": solution,
            "case": self.case_name,
            "seed": self.repeat,
            "cost": round(dollars, 4),
            "outcome": {
                "entries_struck": sum(line["decision"] == "strike" for line in verdicts)
            },
            "files": {
                kind: {"path": name, "sha256": sha256(content).hexdigest()}
                for kind, (name, content) in files.items()
            },
        }
        (folder / "run.json").write_text(json.dumps(content, indent=1) + "\n")

    @staticmethod
    def pack(*, lines: list[dict[str, Any]]) -> bytes:
        """
        :param lines: What is written, one line each.
        :return: The packed file.
        """
        text = "".join(json.dumps(line) + "\n" for line in lines)
        return gzip.compress(text.encode(), mtime=0)


# %% many runs


def carry_out_all(*, runs: list[TrustRun], workers: int) -> None:
    """
    Turn the notes into each form first, then carry out the runs.

    :param runs: The runs.
    :param workers: How many work at the same time.
    """
    writing = {
        run.written_path: run
        for run in runs
        if run.form is not FormName.NOTES and not run.written_path.exists()
    }
    with ProcessPoolExecutor(workers) as pool:
        for done in [pool.submit(run.write_saved) for run in writing.values()]:
            done.result()
        for done in [pool.submit(run.carry_out) for run in runs]:
            print(done.result(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--written-forms", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--workshops", type=int, nargs="+", required=True)
    parser.add_argument("--lots", type=int, nargs="+", required=True)
    parser.add_argument("--repeats", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--forms", type=FormName, nargs="+", default=list(FormName))
    parser.add_argument("--workers", type=int, default=5)
    arguments = parser.parse_args()
    carry_out_all(
        runs=[
            TrustRun(
                form=form,
                workshop=workshop,
                lot_number=lot_number,
                repeat=repeat,
                runs=arguments.runs,
                written_forms=arguments.written_forms,
                model_name=arguments.model,
            )
            for repeat in arguments.repeats
            for workshop in arguments.workshops
            for lot_number in arguments.lots
            for form in arguments.forms
        ],
        workers=arguments.workers,
    )
