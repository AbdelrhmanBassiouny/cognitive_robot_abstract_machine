"""
The two solutions in which a language model writes the entries down in a form that a
program checks and runs.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from enum import StrEnum

from typing_extensions import Any

from asking import AskingStep, Task
from attempts import Attempt
from chain_checker import ChainChecker
from chained_deciding import ChainedDecider
from chained_entries import ChainedEntry
from chained_prompts import ChainedPrompt, describe_entries
from chained_settings import WritingSettings
from chained_solutions import Examination, Solution
from count import SolutionName
from decision_lines import CaseOutcome
from entry_languages import EntryInspector, EntryLanguage, PythonLanguage
from krrood.patterns.called_positionally import called_positionally
from replies import GivenAnswer, ReportedAlarm
from station_runs import StationFailure
from written_entries import WrittenEntry

# %% taking in what was written


class StateKey(StrEnum):
    """
    The keys under which an entry is saved as it was written.
    """

    ENTRY = "entry"
    """
    Its number.
    """

    TEXT = "text"
    """
    How it was written, ``None`` when it cannot be used.
    """

    FAULT = "fault"
    """
    Why it cannot be used, ``None`` when it can.
    """


@dataclass(kw_only=True)
class EntryCollector:
    """
    Takes in the entries of one interview until every one of them can be used.
    """

    language: EntryLanguage
    """
    The form.
    """

    inspector: EntryInspector
    """
    Tries out each entry.
    """

    wanted: set[int]
    """
    The numbers of the entries that have to be written.
    """

    texts: dict[int, str] = field(default_factory=dict)
    """
    How each entry that can be used was written, by number.
    """

    faults: dict[int, str] = field(default_factory=dict)
    """
    Why each of the others cannot be used.
    """

    def read_reply(self, *, text: str) -> dict[str, Any]:
        """
        :param text: What a language model answered.
        :return: The text of each entry in it by its number as a text.
        """
        return {
            str(number): one for number, one in self.language.split(text=text).items()
        }

    @called_positionally
    def find_fault(self, reply: dict[str, str]) -> str | None:
        """
        :param reply: What :meth:`read_reply` returned; what can be used of it is kept.
        :return: Which entries have to be written again and why, ``None`` for none.
        """
        missing = self.wanted - self.texts.keys()
        written = {
            int(number): text
            for number, text in reply.items()
            if int(number) in missing
        }
        wrong = self.inspector.find_faults(texts=written)
        self.texts |= {
            number: text for number, text in written.items() if number not in wrong
        }
        self.faults = {
            number: wrong.get(number, "it was not written")
            for number in sorted(missing - self.texts.keys())
        }
        if not self.faults:
            return None
        lines = [f"- entry {number}: {why}" for number, why in self.faults.items()]
        return ChainedPrompt.CORRECTION.text.format(faults="\n".join(lines))


# %% the solution


@dataclass(kw_only=True)
class WrittenKnowledge(Solution):
    """
    Has every entry written down in a form; programs find the faults and decide.
    """

    settings: WritingSettings
    """
    How the entries are written.
    """

    language: EntryLanguage
    """
    The form.
    """

    inspector: EntryInspector
    """
    Tries out each entry.
    """

    texts: dict[int, str] = field(default_factory=dict)
    """
    How each entry that can be used was written, by number.
    """

    faults: dict[int, str] = field(default_factory=dict)
    """
    Why each of the others could not be used after all corrections.
    """

    @property
    def name(self) -> SolutionName:
        is_python = isinstance(self.language, PythonLanguage)
        return SolutionName.PYTHON if is_python else SolutionName.RULES

    @property
    def shows_answers(self) -> bool:
        """
        Like :meth:`Solution.shows_answers`, but true: a program found the answers.
        """
        return True

    # %% writing

    def prepare(self) -> None:
        """
        Like :meth:`Solution.prepare`, but has each unwritten entry written in the form.
        """
        unwritten = [
            one
            for one in self.entries
            if one.number not in self.texts and one.number not in self.faults
        ]
        groups = itertools.batched(unwritten, self.settings.entries_at_once)
        collectors, _ = self.write(
            step=AskingStep.PREPARE, groups=list(map(list, groups))
        )
        for collector in collectors:
            self.texts |= collector.texts
            self.faults |= collector.faults

    def write(
        self, *, step: AskingStep, groups: list[list[ChainedEntry]]
    ) -> tuple[list[EntryCollector], list[float]]:
        """
        :param step: What the entries are written for.
        :param groups: Entries, those together that are written at once.
        :return: What was written of each group, and how many seconds the language model
            needed for it.
        """
        instructions = ChainedPrompt.WRITE_ENTRIES.fill_in(
            form=self.language.form_prompt.text.format(),
            guide=self.language.explain(guide=self.settings.guide),
        )
        collectors = [
            EntryCollector(
                language=self.language,
                inspector=self.inspector,
                wanted={one.number for one in some},
            )
            for some in groups
        ]
        held = self.interviewer.hold_all(
            step=step,
            tasks=[
                Task(
                    instructions=instructions,
                    question=describe_entries(entries=some),
                    find_fault=collector.find_fault,
                    read_reply=collector.read_reply,
                )
                for some, collector in zip(groups, collectors, strict=True)
            ],
        )
        return collectors, [one.interview.usage.seconds for one in held]

    def describe_state(self) -> list[dict[str, Any]]:
        """
        Like :meth:`Solution.describe_state`, with one item for each written entry.
        """
        return [
            {
                StateKey.ENTRY: number,
                StateKey.TEXT: self.texts.get(number),
                StateKey.FAULT: fault,
            }
            for number, fault in (dict.fromkeys(self.texts) | self.faults).items()
        ]

    def take_over(self, *, state: list[dict[str, Any]]) -> None:
        """
        Like :meth:`Solution.take_over`, but keeps the written entries.
        """
        for one in state:
            if one[StateKey.TEXT] is None:
                self.faults[one[StateKey.ENTRY]] = one[StateKey.FAULT]
            else:
                self.texts[one[StateKey.ENTRY]] = one[StateKey.TEXT]

    # %% what programs do with it

    def read(self) -> dict[int, WrittenEntry]:
        """
        :return: Every entry that can be used, taken apart.
        """
        return self.language.read(text=self.language.join(texts=self.texts)).read_all()

    def find_faults(self) -> list[ReportedAlarm]:
        return self.report(checker=ChainChecker(entries=self.read()))

    @staticmethod
    def report(*, checker: ChainChecker) -> list[ReportedAlarm]:
        """
        :param checker: What looks for faults.
        :return: Every fault it finds.
        """
        return [
            ReportedAlarm(
                alarm=fault.alarm,
                because=f"a program compared all entries; {sorted(fault.ends)} clash",
            )
            for fault in checker.find_faults()
        ]

    def decide(self, *, cases: dict[int, StationFailure]) -> dict[int, GivenAnswer]:
        decider = self.language.make_decider(text=self.language.join(texts=self.texts))
        return {
            number: self.decide_one(decider=decider, case=case)
            for number, case in cases.items()
        }

    @staticmethod
    def decide_one(*, decider: ChainedDecider, case: StationFailure) -> GivenAnswer:
        """
        :param decider: Decides failures.
        :param case: A failure.
        :return: What it decides; what goes wrong in what was written ends only this.
        """
        attempt = Attempt.make(
            work=lambda: decider.decide(station=case.station, failure=case.failure)
        )
        if attempt.fault is not None:
            return GivenAnswer(answer=CaseOutcome.NO_ANSWER, because=attempt.fault)
        return GivenAnswer(
            answer=str(attempt.result),
            because="a program tried every value within twice the noise",
        )

    def examine(self, *, newcomers: list[ChainedEntry]) -> dict[int, Examination]:
        """
        Like :meth:`Solution.examine`, but each is written down and then checked by a program.
        """
        collectors, seconds = self.write(
            step=AskingStep.NEWCOMERS, groups=[[one] for one in newcomers]
        )
        return {
            newcomer.number: self.check_newcomer(
                number=newcomer.number, collector=collector, seconds=needed
            )
            for newcomer, collector, needed in zip(
                newcomers, collectors, seconds, strict=True
            )
        }

    def check_newcomer(
        self, *, number: int, collector: EntryCollector, seconds: float
    ) -> Examination:
        """
        :param number: The number of a new entry.
        :param collector: How it was written.
        :param seconds: How long the language model needed for that.
        :return: What it brings, compared with all other entries.
        """
        begun = time.monotonic()
        if number in collector.faults:
            return Examination(
                alarms=[],
                seconds=seconds,
                because=f"it could not be written down: {collector.faults[number]}",
            )
        fresh = self.language.read(text=self.language.join(texts=collector.texts))
        # The others are read again as well, so that the time is that of a fresh start.
        checker = ChainChecker(entries=self.read() | fresh.read_all())
        alarms = [
            one for one in self.report(checker=checker) if number in one.alarm.entries
        ]
        return Examination(
            alarms=alarms,
            seconds=seconds + time.monotonic() - begun,
            because="a program compared it with all other entries",
        )
