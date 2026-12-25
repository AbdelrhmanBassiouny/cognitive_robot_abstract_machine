"""
Asks a language model many things at the same time and keeps every interview.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import StrEnum

from typing_extensions import Any

from attempts import Attempt
from chained_exceptions import NoReplyError
from interview import Interview
from language_model import LanguageModel, Usage, read_json_object
from notes_desk import OrderedNotes

# %% what is asked


class AskingStep(StrEnum):
    """
    What something is asked for.
    """

    PREPARE = "bring the entries into the form"
    """
    To sort them or to write them down.
    """

    FAULTS = "look for faults"
    """
    To find what is wrong with the entries.
    """

    GUARD = "fill the table of the guard"
    """
    To tell the program behind the notes what breaks.
    """

    CASES = "decide the failures"
    """
    To say which plan the entries lead to.
    """

    NEWCOMERS = "examine the new entries"
    """
    To find what an entry brings that comes at the end.
    """


@dataclass(kw_only=True)
class Task:
    """
    One thing to ask for.
    """

    instructions: str
    """
    What is the same for all tasks of this kind.
    """

    question: str
    """
    What is given to work on.
    """

    find_fault: Callable[[dict[str, Any]], str | None]
    """
    Says what is wrong with an answer, ``None`` when nothing is.
    """

    read_reply: Callable[..., dict[str, Any] | str] = read_json_object
    """
    Takes the answer out of what was said.
    """

    notes: OrderedNotes | None = None
    """
    Where things can be looked up, ``None`` when nothing can.
    """

    look_ups: int = 0
    """
    How many look-ups are allowed.
    """


@dataclass(kw_only=True)
class HeldInterview:
    """
    An interview that is over.
    """

    step: AskingStep
    """
    What it was for.
    """

    interview: Interview
    """
    Everything that was said.
    """

    reply: dict[str, Any] | None
    """
    The last answer that could be read, ``None`` when there was none.
    """


# %% asking


@dataclass(kw_only=True)
class Interviewer:
    """
    Holds interviews.
    """

    language_model: LanguageModel
    """
    Who is asked.
    """

    at_once: int = 8
    """
    How many interviews are held at the same time.
    """

    most_corrections: int = 3
    """
    How often an answer that cannot be used may be corrected.
    """

    held: list[HeldInterview] = field(default_factory=list)
    """
    Every interview so far.
    """

    def hold_all(self, *, step: AskingStep, tasks: list[Task]) -> list[HeldInterview]:
        """
        :param step: What the tasks are for.
        :param tasks: Some tasks.
        :return: One interview for each, in the same order.
        """
        with ThreadPoolExecutor(self.at_once) as threads:
            found = list(
                threads.map(lambda task: self.hold(step=step, task=task), tasks)
            )
        self.held += found
        return found

    def hold(self, *, step: AskingStep, task: Task) -> HeldInterview:
        """
        :param step: What the task is for.
        :param task: The task.
        :return: The interview about it; a reply that says nothing ends it, since asking
            again would only cost the same once more.
        """
        interview = Interview(
            language_model=self.language_model,
            instructions=task.instructions,
            question=task.question,
            desk=task.notes,
            look_ups_left=task.look_ups,
            corrections_left=self.most_corrections,
        )
        held = Attempt.make(
            work=lambda: interview.hold(
                find_fault=task.find_fault, read_reply=task.read_reply
            ),
            expected=NoReplyError,
        )
        return HeldInterview(step=step, interview=interview, reply=held.result)

    def count_without_answer(self) -> int:
        """
        :return: How many interviews ended without anything that could be read.
        """
        return sum(one.reply is None for one in self.held)

    def add_up(self, *, steps: set[AskingStep]) -> Usage:
        """
        :param steps: Some steps.
        :return: What all interviews for them have cost together.
        """
        usages = [vars(one.interview.usage) for one in self.held if one.step in steps]
        return Usage(
            **{name: sum(one[name] for one in usages) for name in vars(Usage())}
        )
