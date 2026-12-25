"""
Entries that a language model writes as Python or as EQL rules, and that a program
checks.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from typing_extensions import Any

from desk import Desk
from drawing import CaseQuestion
from exceptions import NotReadableError, UnusableKnowledgeError
from failures import Failure, Plan
from faults import Alarm, FaultFinder
from forms import (
    ExecutableKnowledge,
    NotesKnowledge,
    PythonKnowledge,
    PythonSource,
    Rule,
    RuleKnowledge,
)
from interview import Interview
from keepers import GrowingPrompt, Keeper, Step
from known_entries import KnownEntry
from language_model import read_json_object
from possible_failures import Condition
from prompt_files import TrustPrompt
from writing import read_python_block

# %% what both written forms have in common


@dataclass(kw_only=True)
class WrittenKeeper(Keeper, ABC):
    """
    Lets a language model write the entries in a form that a program can run and take
    apart; from then on the program answers.
    """

    trial_failures: list[Failure]
    """
    Failures that every written entry has to run for before it is accepted.
    """

    most_written_at_once: int = 50
    """
    How many entries are written at once.
    """

    written: dict[str, ExecutableKnowledge] = field(default_factory=dict)
    """
    For each entry the piece of written knowledge that holds it.
    """

    conditions: dict[str, dict[Plan, Condition]] = field(default_factory=dict)
    """
    For each entry when it names which plan, as it was written.
    """

    faults_left: dict[str, str] = field(default_factory=dict)
    """
    The entries that still could not be used after all corrections, and why.
    """

    @property
    @abstractmethod
    def instructions(self) -> str:
        """
        How this form is written.
        """

    @abstractmethod
    def read_reply(self, *, text: str) -> dict[str, Any] | str:
        """
        :param text: What a language model said.
        :return: What it wrote, or why nothing can be read.
        """

    @abstractmethod
    def build(self, *, reply: dict[str, Any]) -> ExecutableKnowledge:
        """
        :param reply: What a language model wrote.
        :return: The same, ready to run.
        :raises UnusableKnowledgeError: When it lacks something.
        """

    # %% writing

    def prepare(self) -> None:
        for start in range(0, len(self.entries), self.most_written_at_once):
            some = self.entries[start : start + self.most_written_at_once]
            self.write(entries=some, step=Step.PREPARE)

    def write(self, *, entries: list[KnownEntry], step: Step) -> None:
        """
        :param entries: Entries in words, which are kept in this form afterwards.
        :param step: What it is for.
        """

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: What was written.
            :return: What is wrong with it, ``None`` when every entry can be used.
            """
            faults = self.find_faults_of_writing(reply=reply, entries=entries)
            return "; ".join(dict.fromkeys(faults.values())) or None

        interview = Interview(
            language_model=self.language_model,
            instructions=self.instructions.format(
                background=self.background,
                task=self.task.format(
                    entries=self.describe_entries(count=len(entries))
                ),
            ),
            question="\n".join(entry.text for entry in entries),
        )
        reply = interview.hold(find_fault=find_fault, read_reply=self.read_reply) or {}
        self.interviews.append((step, interview))
        faults = self.find_faults_of_writing(reply=reply, entries=entries)
        self.faults_left |= faults
        usable = [entry.name for entry in entries if entry.name not in faults]
        if usable:
            knowledge = self.build(reply=reply)
            self.written |= dict.fromkeys(usable, knowledge)
            self.conditions |= {
                name: knowledge.read_entry(name=name) for name in usable
            }

    @property
    @abstractmethod
    def task(self) -> str:
        """
        What is to be written.
        """

    def find_faults_of_writing(
        self, *, reply: dict[str, Any], entries: list[KnownEntry]
    ) -> dict[str, str]:
        """
        :param reply: What was written.
        :param entries: What should have been written.
        :return: Why an entry cannot be used, for each that cannot.
        """
        try:
            knowledge = self.build(reply=reply)
        except UnusableKnowledgeError as error:
            return {entry.name: error.fault for entry in entries}
        found = {}
        for entry in entries:
            try:
                knowledge.read_entry(name=entry.name)
                for failure in self.trial_failures:
                    knowledge.ask_entry(name=entry.name, failure=failure)
            except (UnusableKnowledgeError, NotReadableError) as error:
                found[entry.name] = error.error_message()
        return found

    # %% answering

    def make_finder(self) -> FaultFinder:
        """
        :return: What compares the entries as they were written.
        """
        return FaultFinder(conditions=dict(self.conditions), demand=self.demand)

    def find_faults(self) -> list[Alarm]:
        return self.make_finder().find_all()

    def examine(self, *, newcomer: KnownEntry) -> list[Alarm]:
        self.write(entries=[newcomer], step=Step.NEWCOMER)
        if newcomer.name not in self.conditions:
            return []
        alarms = self.make_finder().find_about(name=newcomer.name)
        del self.conditions[newcomer.name], self.written[newcomer.name]
        return alarms

    def answer(self, *, questions: list[CaseQuestion]) -> dict[int, list[str]]:
        found = {
            question.number: [
                name
                for name, knowledge in self.written.items()
                if knowledge.try_entry(name=name, failure=question.failure)
            ]
            for question in questions
            if question.failure is not None
        }
        described = [question for question in questions if question.failure is None]
        conditions = self.write_conditions(questions=described)
        finder = self.make_finder()
        return found | {
            number: (
                []
                if isinstance(condition, str)
                else finder.find_possible(described=condition)
            )
            for number, condition in conditions.items()
        }

    def write_conditions(
        self, *, questions: list[CaseQuestion]
    ) -> dict[int, Condition | str]:
        """
        :param questions: Questions about failures that are only described.
        :return: Each description as a condition, or why there is none.
        """
        desk = Desk(knowledge=NotesKnowledge(lot=self.lot, notes=""), episodes=[])

        def read(reply: dict[str, Any]) -> dict[int, Condition | str]:
            """
            :param reply: What a language model wrote.
            :return: The condition for each question, or what is wrong with it.
            """
            return {
                one.number: desk.read_condition(text=str(reply.get(str(one.number))))
                for one in questions
            }

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: What a language model wrote.
            :return: What is wrong with it, ``None`` when nothing is.
            """
            wrong = [
                f"{number}: {condition}"
                for number, condition in read(reply).items()
                if isinstance(condition, str)
            ]
            return "; ".join(wrong) or None

        interview = Interview(
            language_model=self.language_model,
            instructions=GrowingPrompt.WRITE_CONDITIONS.text.format(
                background=self.background
            ),
            question="\n".join(f"{one.number}. {one.text}" for one in questions),
        )
        reply = interview.hold(find_fault=find_fault) or {}
        self.interviews.append((Step.QUESTIONS, interview))
        return read(reply)


# %% the two forms


@dataclass(kw_only=True)
class PythonKeeper(WrittenKeeper):
    """
    Keeps each entry as a Python function.
    """

    @property
    def instructions(self) -> str:
        return TrustPrompt.WRITE_PYTHON.text

    @property
    def task(self) -> str:
        return GrowingPrompt.TASK_PYTHON.text

    def read_reply(self, *, text: str) -> dict[str, Any] | str:
        return read_python_block(text=text)

    def build(self, *, reply: dict[str, Any]) -> PythonKnowledge:
        source = PythonSource(text=reply.get("code", ""))
        # Taking the source apart here lets a syntax error show at once.
        if not source.functions:
            raise UnusableKnowledgeError(fault="there is no function")
        return PythonKnowledge(
            lot=self.lot, entry_source=source, saved_source=PythonSource(text="")
        )


@dataclass(kw_only=True)
class RulesKeeper(WrittenKeeper):
    """
    Keeps each entry as an EQL rule.
    """

    @property
    def instructions(self) -> str:
        return TrustPrompt.WRITE_RULES.text

    @property
    def task(self) -> str:
        return GrowingPrompt.TASK_RULES.text

    def read_reply(self, *, text: str) -> dict[str, Any] | str:
        return read_json_object(text=text)

    def build(self, *, reply: dict[str, Any]) -> RuleKnowledge:
        rules = [Rule.from_json(data=one) for one in reply.get("rules", [])]
        return RuleKnowledge(lot=self.lot, entry_rules=rules, saved_rules=[])
