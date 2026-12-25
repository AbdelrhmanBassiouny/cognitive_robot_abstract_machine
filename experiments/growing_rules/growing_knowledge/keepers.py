"""
What every form of the knowledge can be asked, and how a language model does it with
the entries in words.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property
from pathlib import Path

from typing_extensions import Any

from desk import Desk
from drawing import CaseQuestion
from entries import Demand, Lot
from faults import Alarm
from forms import NotesKnowledge
from interview import Interview
from known_entries import KnownEntry
from language_model import LanguageModel
from possible_failures import FailureShape
from prompt_files import describe_background

# %% the texts


class GrowingPrompt(StrEnum):
    """
    The texts a language model gets, by the name of their file.
    """

    ENTRIES = "entries"
    """
    What the entries are.
    """

    FAULTS = "faults"
    """
    What can be wrong with an entry.
    """

    FIND_FAULTS = "find_faults"
    """
    To look for what is wrong.
    """

    LOOK_UPS = "look_ups"
    """
    What can be looked up.
    """

    SORT = "sort"
    """
    To sort the entries, so that they can be read in parts.
    """

    QUESTIONS = "questions"
    """
    To answer questions from the entries.
    """

    TASK_PYTHON = "task_python"
    """
    To write the entries as Python.
    """

    TASK_RULES = "task_rules"
    """
    To write the entries as rules.
    """

    WRITE_CONDITIONS = "write_conditions"
    """
    To write descriptions of failures as conditions.
    """

    @property
    def text(self) -> str:
        """
        What the file says.
        """
        return (Path(__file__).parent / "prompts" / f"{self.value}.md").read_text()


# %% what every form can be asked


class Step(StrEnum):
    """
    What a language model was asked for.
    """

    PREPARE = "prepare"
    """
    To sort the entries or to write them in another form.
    """

    CHECK = "check"
    """
    To find what is wrong with all of them.
    """

    NEWCOMER = "newcomer"
    """
    To find what is wrong with one new entry beside all others.
    """

    QUESTIONS = "questions"
    """
    To answer questions.
    """


@dataclass(kw_only=True)
class Keeper(ABC):
    """
    Keeps the entries in one form and answers for them.
    """

    language_model: LanguageModel
    """
    Who reads or writes.
    """

    demand: Demand
    """
    The written demand.
    """

    entries: list[KnownEntry]
    """
    The entries, by their numbers.
    """

    interviews: list[tuple[Step, Interview]] = field(default_factory=list)
    """
    Everything a language model was asked, with what it was for.
    """

    @property
    def met_failures(self) -> int:
        """
        How many failures the robot has met, which the background tells.
        """
        return 300

    @cached_property
    def lot(self) -> Lot:
        """
        The demand with no entries, for the texts and tools of the trust test.
        """
        return Lot(
            workshop=0, after=self.met_failures, lot_number=0, demand=self.demand
        )

    @cached_property
    def background(self) -> str:
        """
        What everybody is told about the robot.
        """
        return describe_background(lot=self.lot)

    @staticmethod
    def describe_entries(*, count: int) -> str:
        """
        :param count: How many entries there are.
        :return: What everybody is told about them.
        """
        return GrowingPrompt.ENTRIES.text.format(count=count)

    @abstractmethod
    def prepare(self) -> None:
        """
        Do once what has to be done before anything can be asked.
        """

    @abstractmethod
    def find_faults(self) -> list[Alarm]:
        """
        :return: Everything that seems to be wrong with the entries.
        """

    @abstractmethod
    def examine(self, *, newcomer: KnownEntry) -> list[Alarm]:
        """
        :param newcomer: A new entry, which does not stay.
        :return: Everything that seems to be wrong with it, alone and beside the others.
        """

    @abstractmethod
    def answer(self, *, questions: list[CaseQuestion]) -> dict[int, list[str]]:
        """
        :param questions: Some questions.
        :return: The names of entries for each question, by its number.
        """


# %% reading the entries in words


@dataclass(kw_only=True)
class NotesDesk:
    """
    Answers the look-ups of a language model that reads the entries in words.
    """

    entries: list[KnownEntry]
    """
    All entries, also those it does not see.
    """

    lot: Lot
    """
    The demand.
    """

    most_shown: int = 60
    """
    How many entries one search shows at most.
    """

    def answer(self, *, look_up: Any) -> str:
        """
        :param look_up: The look-up as a language model wrote it.
        :return: What was found, or why nothing could be looked up.
        """
        match look_up:
            case {"look_up": "search", "words": [*words]}:
                return self.search(words=[str(word).lower() for word in words])
            case {"look_up": "can_be_true", "condition": str(condition)}:
                knowledge = NotesKnowledge(lot=self.lot, notes="")
                return Desk(knowledge=knowledge, episodes=[]).answer(look_up=look_up)
        return "There is no such look-up."

    def search(self, *, words: list[str]) -> str:
        """
        :param words: Some words or parts of words in small letters.
        :return: Every entry that contains all of them.
        """
        found = [
            entry.text
            for entry in self.entries
            if all(word in entry.text.lower() for word in words)
        ]
        shown = "\n".join(found[: self.most_shown])
        return f"{len(found)} entries, of which are shown the first {self.most_shown}:\n{shown}"


@dataclass(kw_only=True)
class NotesKeeper(Keeper):
    """
    Lets a language model read the entries in words.

    Many entries are sorted once by what stands there and how the try ended, so that a
    new one is compared only with those it can meet.
    """

    most_at_once: int = 600
    """
    How many entries are read at once, as long as those of one place fit.
    """

    most_beside_newcomer: int = 80
    """
    From how many entries on a new one is compared only with those of its place.
    """

    most_sorted_at_once: int = 75
    """
    How many entries are sorted at once.
    """

    look_ups_for_each_reading: int = 10
    """
    How many look-ups are allowed each time.
    """

    places: dict[str, str] = field(default_factory=dict)
    """
    Where the language model sorted each entry.
    """

    @property
    def is_read_in_parts(self) -> bool:
        """
        Whether there are too many entries for one reading.
        """
        return len(self.entries) > self.most_at_once

    @property
    def is_sorted(self) -> bool:
        """
        Whether the entries are sorted before anything else is done with them.
        """
        return self.is_read_in_parts or len(self.entries) > self.most_beside_newcomer

    @staticmethod
    def name_place(*, shape: FailureShape) -> str:
        """
        :param shape: What stands there and how the try ended.
        :return: How the language model calls it.
        """
        return f"{shape.kind.name} {shape.ending.name}"

    def prepare(self) -> None:
        if not self.is_sorted:
            return
        step = self.most_sorted_at_once
        for start in range(0, len(self.entries), step):
            self.places |= self.sort(entries=self.entries[start : start + step])

    def sort(self, *, entries: list[KnownEntry]) -> dict[str, str]:
        """
        :param entries: Some entries.
        :return: The place of each, by name; one the language model gets wrong three
            times is left out.
        """
        known = {self.name_place(shape=shape) for shape in FailureShape.every_known()}

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: The final answer.
            :return: Which entries have no usable place, ``None`` when all have one.
            """
            missing = [one.name for one in entries if reply.get(one.name) not in known]
            return f"no usable place for {', '.join(missing)}" if missing else None

        interview = Interview(
            language_model=self.language_model,
            instructions=GrowingPrompt.SORT.text.format(
                background=self.background,
                entries=self.describe_entries(count=len(self.entries)),
            ),
            question="\n".join(entry.text for entry in entries),
        )
        reply = interview.hold(find_fault=find_fault) or {}
        self.interviews.append((Step.PREPARE, interview))
        return {
            entry.name: reply[entry.name]
            for entry in entries
            if reply.get(entry.name) in known
        }

    @property
    def parts(self) -> list[list[KnownEntry]]:
        """
        The entries in parts that are read at once; entries of one place stay together.
        """
        if not self.is_read_in_parts:
            return [self.entries]
        by_place: dict[str, list[KnownEntry]] = {}
        for entry in self.entries:
            by_place.setdefault(self.places.get(entry.name, ""), []).append(entry)
        parts: list[list[KnownEntry]] = []
        for place in sorted(by_place):
            some = by_place[place]
            if parts and len(parts[-1]) + len(some) <= self.most_at_once:
                parts[-1] += some
            else:
                parts.append(list(some))
        return parts

    def find_place(self, *, place: str) -> list[KnownEntry]:
        """
        :param place: What stands there and how the try ended.
        :return: The entries that were sorted there.
        """
        return [entry for entry in self.entries if self.places.get(entry.name) == place]

    def write_look_ups(self) -> str:
        """
        :return: What can be looked up, in words.
        """
        return GrowingPrompt.LOOK_UPS.text.format(
            number_of_look_ups=self.look_ups_for_each_reading, count=len(self.entries)
        )

    def hold(
        self, *, step: Step, instructions: str, question: str, needed: list[str]
    ) -> dict[str, Any]:
        """
        :param step: What it is for.
        :param instructions: The instructions.
        :param question: The task.
        :param needed: The keys whose values have to be lists.
        :return: The answer.
        """

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: The final answer.
            :return: Which lists are missing, ``None`` when none is.
            """
            missing = [key for key in needed if not isinstance(reply.get(key), list)]
            return f"no list for {', '.join(missing)}" if missing else None

        interview = Interview(
            language_model=self.language_model,
            instructions=instructions,
            question=question,
            desk=NotesDesk(entries=self.entries, lot=self.lot),
            look_ups_left=self.look_ups_for_each_reading,
        )
        reply = interview.hold(find_fault=find_fault) or {}
        self.interviews.append((step, interview))
        return {
            key: reply[key] if isinstance(reply.get(key), list) else []
            for key in needed
        }

    def look_for_faults(
        self, *, step: Step, entries: list[KnownEntry], scope: str
    ) -> list[Alarm]:
        """
        :param step: What it is for.
        :param entries: The entries that are read.
        :param scope: Which of them are to be checked, in words.
        :return: What the language model finds wrong.
        """
        reply = self.hold(
            step=step,
            instructions=GrowingPrompt.FIND_FAULTS.text.format(
                background=self.background,
                entries=self.describe_entries(count=len(self.entries)),
                faults=GrowingPrompt.FAULTS.text,
                look_ups=self.write_look_ups(),
                scope=scope,
            ),
            question="\n".join(entry.text for entry in entries),
            needed=["faults"],
        )
        alarms = [Alarm.from_json(data=one) for one in reply["faults"]]
        return [alarm for alarm in alarms if alarm is not None]

    def find_faults(self) -> list[Alarm]:
        scope = (
            "You read them in parts. This part holds everything about its kinds of failure, so "
            "entries of other parts cannot disturb these."
            if self.is_read_in_parts
            else "Here are all of them."
        )
        return [
            alarm
            for part in self.parts
            for alarm in self.look_for_faults(
                step=Step.CHECK, entries=part, scope=scope
            )
        ]

    def examine(self, *, newcomer: KnownEntry) -> list[Alarm]:
        others = self.entries
        if self.is_sorted:
            before = len(self.interviews)
            place = self.sort(entries=[newcomer]).get(newcomer.name, "")
            self.interviews[before:] = [
                (Step.NEWCOMER, one) for _, one in self.interviews[before:]
            ]
            others = self.find_place(place=place)
        alarms = self.look_for_faults(
            step=Step.NEWCOMER,
            entries=[*others, newcomer],
            scope=f"Only {newcomer.name}, the last one below, is new. Check it alone and against the "
            "others, which were checked before: name only faults in which it takes part. No entry that is missing below can "
            "apply to the same failure.",
        )
        return [alarm for alarm in alarms if newcomer.name in alarm.names]

    def answer(self, *, questions: list[CaseQuestion]) -> dict[int, list[str]]:
        by_place: dict[str, list[CaseQuestion]] = {}
        for question in questions:
            place = (
                self.name_place(shape=question.shape) if self.is_read_in_parts else ""
            )
            by_place.setdefault(place, []).append(question)
        found = {}
        for place, some in by_place.items():
            readable = self.find_place(place=place) if place else self.entries
            entries = "\n".join(one.text for one in readable)
            asked = "\n".join(f"{one.number}. {one.text}" for one in some)
            reply = self.hold(
                step=Step.QUESTIONS,
                instructions=GrowingPrompt.QUESTIONS.text.format(
                    background=self.background,
                    entries=self.describe_entries(count=len(self.entries)),
                    look_ups=self.write_look_ups(),
                ),
                question=f"{entries}\n\nThe questions:\n\n{asked}",
                needed=[str(one.number) for one in some],
            )
            found |= {
                int(number): [str(name) for name in names]
                for number, names in reply.items()
            }
        return found
