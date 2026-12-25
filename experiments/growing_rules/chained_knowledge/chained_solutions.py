"""
What every solution does with the entries, and the one that keeps nothing in order.
"""

from __future__ import annotations

import itertools
import math
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass, replace

from typing_extensions import Any

from asking import AskingStep, HeldInterview, Interviewer, Task
from chained_entries import ChainedEntry
from chained_prompts import (
    ChainedPrompt,
    describe_entries,
    describe_failures,
    describe_noise,
)
from chained_settings import ModelAloneSettings
from count import SolutionName
from replies import AlarmReader, AnswerReader, GivenAnswer, ReportedAlarm
from station_runs import StationFailure

# %% what every solution does


@dataclass(kw_only=True, frozen=True)
class Examination:
    """
    What was said about an entry that came at the end.
    """

    alarms: list[ReportedAlarm]
    """
    The faults it takes part in.
    """

    seconds: float
    """
    How long writing it down and checking it took.
    """

    because: str
    """
    How it was examined.
    """


@dataclass(kw_only=True)
class Solution(ABC):
    """
    Finds the faults among some entries, decides failures with them and examines new
    ones.
    """

    entries: list[ChainedEntry]
    """
    The entries in the order in which they came; only their words are used.
    """

    interviewer: Interviewer
    """
    Asks the language model.
    """

    @property
    @abstractmethod
    def name(self) -> SolutionName:
        """
        Which solution it is.
        """

    @property
    def shows_answers(self) -> bool:
        """
        Whether a program works the answers out for every possible failure.
        """
        return False

    @property
    def numbers(self) -> set[int]:
        """
        The numbers of the entries.
        """
        return {entry.number for entry in self.entries}

    def prepare(self) -> None:
        """
        Bring the entries into the form in which they are kept.
        """

    @abstractmethod
    def find_faults(self) -> list[ReportedAlarm]:
        """
        :return: Everything that is said to be wrong.
        """

    @abstractmethod
    def decide(self, *, cases: dict[int, StationFailure]) -> dict[int, GivenAnswer]:
        """
        :param cases: Some failures by number.
        :return: The answer for each that has one.
        """

    def examine(self, *, newcomers: list[ChainedEntry]) -> dict[int, Examination]:
        """
        :param newcomers: Entries that came at the end, each to be examined without the
            others.
        :return: What was found, by number; empty when the solution cannot do it.
        """
        return {}

    def describe_state(self) -> list[dict[str, Any]]:
        """
        :return: What the entries were brought into, as plain values.
        """
        return []

    def take_over(self, *, state: list[dict[str, Any]]) -> None:
        """
        Use what was brought into the form before, so that only the rest is left to do.

        :param state: What :meth:`describe_state` returned for a part of the entries.
        """

    # %% what the solutions share that read

    def read_repeatedly(
        self,
        *,
        tasks: list[Task],
        readings: int,
        reader: AlarmReader,
    ) -> list[ReportedAlarm]:
        """
        :param tasks: What is to be read for faults.
        :param readings: How often; from the second time on only what is missing is asked
            for.
        :param reader: Reads the answers.
        :return: Every alarm, each group of entries once.
        """
        found: list[list[ReportedAlarm]] = [[] for _ in tasks]
        for reading in range(readings):
            again = [
                task if not reading else self.add_reading(task=task, found=some)
                for task, some in zip(tasks, found, strict=True)
            ]
            held = self.interviewer.hold_all(step=AskingStep.FAULTS, tasks=again)
            for some, one in zip(found, held, strict=True):
                some += reader.read(reply=one.reply)
        by_entries: dict[frozenset[int], ReportedAlarm] = {}
        for some in found:
            for one in some:
                by_entries.setdefault(one.alarm.entries, one)
        return list(by_entries.values())

    @staticmethod
    def add_reading(*, task: Task, found: list[ReportedAlarm]) -> Task:
        """
        :param task: What was read already.
        :param found: What was found then.
        :return: The task to look for what is missing.
        """
        named = "\n".join(
            f"- {one.alarm.kind}: {sorted(one.alarm.entries)}" for one in found
        )
        more = ChainedPrompt.SECOND_READING.text.format(found=named or "- none")
        return replace(task, question=f"{task.question}\n\n{more}")

    @staticmethod
    def collect_answers(
        *, held: Iterable[HeldInterview], cases: dict[int, StationFailure]
    ) -> dict[int, GivenAnswer]:
        """
        :param held: Interviews about some failures.
        :param cases: All failures.
        :return: The first answer for each.
        """
        found: dict[int, GivenAnswer] = {}
        for one in held:
            for number, given in AnswerReader(numbers=set(cases)).read(reply=one.reply):
                found.setdefault(number, given)
        return found

    @staticmethod
    def describe_cases(*, cases: dict[int, StationFailure]) -> str:
        """
        :param cases: Some failures by number.
        :return: What the robot knows of them.
        """
        return describe_failures(
            failures={
                number: (one.station, one.failure) for number, one in cases.items()
            }
        )


# %% the model that reads the entries as they came


@dataclass(kw_only=True)
class ModelAlone(Solution):
    """
    Reads the entries in the order in which they came and keeps nothing.
    """

    settings: ModelAloneSettings
    """
    How it reads.
    """

    cases_at_once: int = 12
    """
    How many failures it gets together with all entries.
    """

    @property
    def name(self) -> SolutionName:
        return SolutionName.MODEL_ALONE

    def find_faults(self) -> list[ReportedAlarm]:
        size = math.ceil(len(self.entries) / self.settings.parts)
        reader = AlarmReader(known=self.numbers)
        parts = list(itertools.batched(self.entries, size))
        return self.read_repeatedly(
            tasks=[
                Task(
                    instructions=ChainedPrompt.FIND_IN_EVERYTHING.fill_in(
                        part=self.describe_part(place=place, count=len(parts))
                    ),
                    question=describe_entries(entries=part),
                    find_fault=reader.find_fault,
                )
                for place, part in enumerate(parts, 1)
            ],
            readings=self.settings.readings,
            reader=reader,
        )

    @staticmethod
    def describe_part(*, place: int, count: int) -> str:
        """
        :param place: Which part it is, from 1.
        :param count: How many parts there are.
        :return: The words that tell the reader.
        """
        return "all of them" if count == 1 else f"part {place} of {count}"

    def decide(self, *, cases: dict[int, StationFailure]) -> dict[int, GivenAnswer]:
        instructions = ChainedPrompt.DECIDE.fill_in(
            knowledge=ChainedPrompt.KNOWLEDGE_WHOLE.text.format(
                count=len(self.entries)
            ),
            noise=describe_noise(),
            look_ups="",
        )
        groups = [
            dict(some) for some in itertools.batched(cases.items(), self.cases_at_once)
        ]
        everything = describe_entries(entries=self.entries)
        held = self.interviewer.hold_all(
            step=AskingStep.CASES,
            tasks=[
                Task(
                    instructions=instructions,
                    question=f"{everything}\n\n{self.describe_cases(cases=some)}",
                    find_fault=AnswerReader(numbers=set(some)).find_fault,
                )
                for some in groups
            ],
        )
        return self.collect_answers(held=held, cases=cases)
