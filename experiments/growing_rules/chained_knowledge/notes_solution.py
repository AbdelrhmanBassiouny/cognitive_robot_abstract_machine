"""
The notes in words that are kept in order, and the table for the program behind them.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from typing_extensions import Any

from asking import AskingStep, Task
from chained_entries import ChainedEntry
from chained_prompts import ChainedPrompt, describe_entries, describe_noise
from chained_settings import NotesSettings, PageLayout
from chained_solutions import Examination, Solution
from count import SolutionName
from krrood.adapters.json_serializer import from_json, to_json
from notes_desk import EntryCard, LookUpLimit, NotesGuard, OrderedNotes
from replies import (
    AlarmReader,
    AnswerReader,
    CardReader,
    GivenAnswer,
    ReportedAlarm,
    TableReader,
)
from station_runs import StationFailure


@dataclass(kw_only=True)
class NotesInOrder(Solution):
    """
    Sorts the entries onto pages, reads page by page and looks up what is linked.
    """

    settings: NotesSettings
    """
    How it sorts and reads.
    """

    stations_at_once: int = 10
    """
    For how many stations what breaks there is asked at once.
    """

    look_ups: int = field(default_factory=lambda: LookUpLimit().allowed)
    """
    How many look-ups a reader of one page may make.
    """

    cards: dict[int, EntryCard] = field(default_factory=dict)
    """
    The card of each entry that was sorted.
    """

    @property
    def name(self) -> SolutionName:
        return SolutionName.NOTES

    @property
    def notes(self) -> OrderedNotes:
        """
        The entries in order.
        """
        return OrderedNotes(entries=self.entries, cards=self.cards)

    # %% putting the entries in order

    def prepare(self) -> None:
        """
        Like :meth:`Solution.prepare`, but asks for the card of each entry without one.
        """
        unsorted = [one for one in self.entries if one.number not in self.cards]
        groups = list(itertools.batched(unsorted, self.settings.sorted_at_once))
        readers = [CardReader(numbers={one.number for one in some}) for some in groups]
        held = self.interviewer.hold_all(
            step=AskingStep.PREPARE,
            tasks=[
                Task(
                    instructions=ChainedPrompt.SORT.fill_in(),
                    question=describe_entries(entries=some),
                    find_fault=reader.find_fault,
                )
                for some, reader in zip(groups, readers, strict=True)
            ],
        )
        for reader, one in zip(readers, held, strict=True):
            self.cards |= {card.number: card for card in reader.read(reply=one.reply)}

    def describe_state(self) -> list[dict[str, Any]]:
        """
        Like :meth:`Solution.describe_state`, with one item for each card.
        """
        return [to_json(card) for card in self.cards.values()]

    def take_over(self, *, state: list[dict[str, Any]]) -> None:
        """
        Like :meth:`Solution.take_over`, but keeps the cards.
        """
        cards: list[EntryCard] = [from_json(one) for one in state]
        self.cards |= {card.number: card for card in cards}

    # %% what a reader gets

    def write_page(self, *, notes: OrderedNotes, station: int | None) -> str:
        """
        :param notes: The entries in order.
        :param station: A station, ``None`` for what holds at all of them.
        :return: What is given to the reader of its page.
        """
        everywhere = (
            f"All stations: {notes.show(numbers=notes.find_page(station=None))}"
        )
        if station is None:
            return everywhere
        page = notes.show_page(station=station)
        if self.settings.layout is PageLayout.STATION:
            return page
        linked = [
            notes.show_page(station=one) for one in notes.follow_links(station=station)
        ]
        return "\n\n".join([page, *linked, everywhere])

    @property
    def page_note(self) -> str:
        """
        What the reader of a page is told about it.
        """
        return {
            PageLayout.STATION: ChainedPrompt.PAGE_STATION,
            PageLayout.CHAIN: ChainedPrompt.PAGE_CHAIN,
        }[self.settings.layout].text

    def describe_look_ups(self, *, notes: OrderedNotes) -> str:
        """
        :param notes: The entries in order.
        :return: What can be looked up, with the index.
        """
        return ChainedPrompt.LOOK_UPS.text.format(
            look_ups=self.look_ups,
            most_shown=notes.most_shown,
            index=notes.write_index(),
        )

    # %% the work

    def find_faults(self) -> list[ReportedAlarm]:
        notes, reader = self.notes, AlarmReader(known=self.numbers)
        instructions = ChainedPrompt.FIND_FROM_PAGE.fill_in(
            count=len(self.entries),
            page=self.page_note,
            look_ups=self.describe_look_ups(notes=notes),
        )
        return self.read_repeatedly(
            tasks=[
                Task(
                    instructions=instructions,
                    question=self.write_page(notes=notes, station=station),
                    find_fault=reader.find_fault,
                    notes=notes,
                    look_ups=self.look_ups,
                )
                for station in (None, *notes.stations)
            ],
            readings=self.settings.readings,
            reader=reader,
        )

    def decide(self, *, cases: dict[int, StationFailure]) -> dict[int, GivenAnswer]:
        notes = self.notes
        instructions = ChainedPrompt.DECIDE.fill_in(
            knowledge=ChainedPrompt.KNOWLEDGE_PAGES.text.format(
                count=len(self.entries), page=self.page_note
            ),
            noise=describe_noise(),
            look_ups=self.describe_look_ups(notes=notes),
        )
        by_station: dict[int, dict[int, StationFailure]] = {}
        for number, case in cases.items():
            by_station.setdefault(case.station, {})[number] = case
        held = self.interviewer.hold_all(
            step=AskingStep.CASES,
            tasks=[
                Task(
                    instructions=instructions,
                    question=f"{self.write_page(notes=notes, station=station)}\n\n"
                    f"{self.describe_cases(cases=some)}",
                    find_fault=AnswerReader(numbers=set(some)).find_fault,
                    notes=notes,
                    look_ups=self.look_ups,
                )
                for station, some in by_station.items()
            ],
        )
        return self.collect_answers(held=held, cases=cases)

    def examine(self, *, newcomers: list[ChainedEntry]) -> dict[int, Examination]:
        """
        Like :meth:`Solution.examine`, but a reader of the notes says what each breaks.
        """
        notes = self.notes
        instructions = ChainedPrompt.EXAMINE_NEWCOMER.fill_in(
            count=len(self.entries), look_ups=self.describe_look_ups(notes=notes)
        )
        readers = [
            AlarmReader(known={*self.numbers, one.number}, newcomer=one.number)
            for one in newcomers
        ]
        held = self.interviewer.hold_all(
            step=AskingStep.NEWCOMERS,
            tasks=[
                Task(
                    instructions=instructions,
                    question=f"The new entry:\n{newcomer.text}",
                    find_fault=reader.find_fault,
                    notes=notes,
                    look_ups=self.look_ups,
                )
                for newcomer, reader in zip(newcomers, readers, strict=True)
            ],
        )
        return {
            newcomer.number: Examination(
                alarms=reader.read(reply=one.reply),
                seconds=one.interview.usage.seconds,
                because="the language model read the entry and looked others up",
            )
            for newcomer, reader, one in zip(newcomers, readers, held, strict=True)
        }

    # %% the program behind the notes

    def make_guard(self) -> NotesGuard:
        """
        :return: The guard, with the table that the language model fills from its notes.
        """
        notes = self.notes
        families = sorted(
            notes.stations,
            key=lambda one: ([one, *notes.follow_links(station=one)][-1], one),
        )
        readers = [
            TableReader(stations=list(some))
            for some in itertools.batched(families, self.stations_at_once)
        ]
        held = self.interviewer.hold_all(
            step=AskingStep.GUARD,
            tasks=[
                Task(
                    instructions=ChainedPrompt.LIST_WHAT_BREAKS.fill_in(
                        stations=", ".join(map(str, reader.stations))
                    ),
                    question=self.write_linked_pages(
                        notes=notes, stations=reader.stations
                    ),
                    find_fault=reader.find_fault,
                )
                for reader in readers
            ],
        )
        guard = NotesGuard()
        for reader, one in zip(readers, held, strict=True):
            guard.weak |= reader.read(reply=one.reply)
        return guard

    @staticmethod
    def write_linked_pages(*, notes: OrderedNotes, stations: list[int]) -> str:
        """
        :param notes: The entries in order.
        :param stations: Some stations.
        :return: Their pages, those of every station they are built like, and what holds
            at all stations.
        """
        linked = {
            other
            for station in stations
            for other in (station, *notes.follow_links(station=station))
        }
        pages = [notes.show_page(station=one) for one in sorted(linked)]
        everywhere = notes.show(numbers=notes.find_page(station=None))
        return "\n\n".join([*pages, f"All stations: {everywhere}"])
