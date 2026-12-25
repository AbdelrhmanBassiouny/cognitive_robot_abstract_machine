"""
Lets a language model turn the notes and the new entries into a form a program can run.
"""

from __future__ import annotations

from dataclasses import dataclass

from typing_extensions import Any

from entries import Lot
from exceptions import NotReadableError, UnusableKnowledgeError
from failures import Failure
from forms import (
    ExecutableKnowledge,
    FormName,
    PythonKnowledge,
    PythonSource,
    Rule,
    RuleKnowledge,
)
from interview import Interview
from language_model import LanguageModel, read_json_object
from prompt_files import TrustPrompt, describe_background, describe_entries
from saved import SavedKnowledge

# %% reading what was written


def read_python_block(*, text: str) -> dict[str, Any] | str:
    """
    :param text: What a language model said.
    :return: The Python code in it, or what is wrong.
    """
    _, found, rest = text.partition("```python")
    code, closed, _ = rest.partition("```")
    if not found or not closed:
        return "there is no block of Python code in it"
    return {"code": code.strip() + "\n"}


# %% writing


@dataclass(kw_only=True)
class Written:
    """
    What a language model wrote, still as plain values.
    """

    reply: dict[str, Any]
    """
    The code or the rules.
    """

    interview: Interview
    """
    How it came about.
    """

    fault: str | None
    """
    What is still wrong with it, ``None`` when nothing is.
    """


@dataclass(kw_only=True)
class KnowledgeWriter:
    """
    Writes knowledge in one executable form.

    Both forms get the same material, the same number of corrections and the same kind
    of feedback: whether what they wrote runs for every failure met so far.
    """

    form: FormName
    """
    The form.
    """

    language_model: LanguageModel
    """
    Who writes.
    """

    saved: SavedKnowledge
    """
    What the robot saved and met.
    """

    lot: Lot
    """
    The new entries.
    """

    @property
    def failures(self) -> list[Failure]:
        """
        Every failure met so far.
        """
        return [episode.failure for episode in self.saved.episodes]

    def write_saved(self) -> Written:
        """
        :return: The notes in this form.
        """
        task = {
            FormName.PYTHON: TrustPrompt.TASK_SAVED_PYTHON,
            FormName.RULES: TrustPrompt.TASK_SAVED_RULES,
        }[self.form].text
        return self.write(
            task=task, material=self.saved.notes, find_fault=self.find_saved_fault
        )

    def write_entries(self) -> Written:
        """
        :return: The new entries in this form.
        """
        task = {
            FormName.PYTHON: TrustPrompt.TASK_ENTRIES_PYTHON,
            FormName.RULES: TrustPrompt.TASK_ENTRIES_RULES,
        }[self.form].text.format(entries=describe_entries(lot=self.lot))
        return self.write(
            task=task, material=self.lot.text, find_fault=self.find_entries_fault
        )

    def write(self, *, task: str, material: str, find_fault: Any) -> Written:
        """
        :param task: What to write.
        :param material: What it is made from.
        :param find_fault: Says what is wrong with a reply.
        :return: What was written.
        """
        frame, read_reply = {
            FormName.PYTHON: (TrustPrompt.WRITE_PYTHON, read_python_block),
            FormName.RULES: (TrustPrompt.WRITE_RULES, read_json_object),
        }[self.form]
        interview = Interview(
            language_model=self.language_model,
            instructions=frame.text.format(
                background=describe_background(lot=self.lot), task=task
            ),
            question=material,
        )
        reply = interview.hold(find_fault=find_fault, read_reply=read_reply) or {}
        return Written(reply=reply, interview=interview, fault=find_fault(reply))

    # %% faults

    def find_saved_fault(self, reply: dict[str, Any]) -> str | None:
        """
        :param reply: The notes in this form.
        :return: What is wrong with them, ``None`` when they run for every failure.
        """
        try:
            knowledge = self.build(saved_reply=reply, entries_reply=None)
            for failure in self.failures:
                knowledge.ask_saved(failure=failure)
        except UnusableKnowledgeError as error:
            return error.fault
        return None

    def find_entries_fault(self, reply: dict[str, Any]) -> str | None:
        """
        :param reply: The entries in this form.
        :return: What is wrong with them, ``None`` when they run for every failure and
            the checker can read them.
        """
        try:
            knowledge = self.build(saved_reply=None, entries_reply=reply)
            for entry in self.lot.entries:
                for failure in self.failures:
                    knowledge.ask_entry(name=entry.name, failure=failure)
                knowledge.read_entry(name=entry.name)
        except UnusableKnowledgeError as error:
            return error.fault
        except NotReadableError as error:
            return error.error_message()
        return None

    def build(
        self,
        *,
        saved_reply: dict[str, Any] | None,
        entries_reply: dict[str, Any] | None,
    ) -> ExecutableKnowledge:
        """
        :param saved_reply: The notes in this form, ``None`` for none.
        :param entries_reply: The entries in this form, ``None`` for none.
        :return: The knowledge, ready to run.
        :raises UnusableKnowledgeError: When a reply lacks something.
        """
        if self.form is FormName.PYTHON:
            return PythonKnowledge(
                lot=self.lot,
                entry_source=PythonSource(text=(entries_reply or {}).get("code", "")),
                saved_source=PythonSource(text=(saved_reply or {}).get("code", "")),
            )
        saved_rules, entry_rules = (
            [Rule.from_json(data=one) for one in (reply or {}).get("rules", [])]
            for reply in (saved_reply, entries_reply)
        )
        return RuleKnowledge(
            lot=self.lot, entry_rules=entry_rules, saved_rules=saved_rules
        )
