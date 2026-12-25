"""
Notes in words that are kept in order: a card for each entry, pages for stations and
names, and the look-ups with which a reader follows links from page to page.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property

from typing_extensions import Any, Self

from answers import NoPlan
from chained_entries import ChainedEntry
from failures import Failure, ObjectKind, Plan
from statements import (
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Strength,
)

# %% what is noted beside each entry


@dataclass(kw_only=True, frozen=True)
class EntryCard:
    """
    Where an entry belongs, as whoever sorts the notes writes it down.
    """

    number: int
    """
    The number of the entry.
    """

    station: int | None
    """
    The station it is about, ``None`` when it holds at all of them.
    """

    built_like: int | None = None
    """
    The station this one is built like, if the entry says so.
    """

    names: frozenset[str] = frozenset()
    """
    Every name for a situation it mentions.
    """

    @classmethod
    def from_entry(cls, *, entry: ChainedEntry) -> Self:
        """
        :param entry: An entry.
        :return: The card without any mistake; a language model has to write its own.
        """
        said = entry.said
        names: set[str] = set()
        match said:
            case ExceptionStatement(word=word):
                names = {word.value}
            case RuleStatement(conditions=conditions, conclusion=conclusion):
                names = {word.value for word in conditions.words}
                if not isinstance(conclusion, Plan):
                    names.add(conclusion.value)
        return cls(
            number=entry.number,
            station=said.station,
            built_like=said.model if isinstance(said, LinkStatement) else None,
            names=frozenset(names),
        )


# %% looking things up


class LookUp(StrEnum):
    """
    What can be looked up.
    """

    STATIONS = "stations"
    """
    The pages of some stations.
    """

    EVERYWHERE = "everywhere"
    """
    The page with what holds at all stations.
    """

    NAMES = "names"
    """
    Every entry that mentions one of some names, at some stations or anywhere.
    """

    ENTRIES = "entries"
    """
    Some entries by their numbers.
    """

    SEARCH = "search"
    """
    Every entry that contains all of some words.
    """


@dataclass(kw_only=True)
class OrderedNotes:
    """
    The entries with their cards, and what a reader can look up in them.
    """

    entries: list[ChainedEntry]
    """
    All entries.
    """

    cards: dict[int, EntryCard]
    """
    The card of each entry, by its number; one without a card is only found by a search.
    """

    most_shown: int = 150
    """
    How many entries one look-up shows at most.
    """

    @cached_property
    def by_number(self) -> dict[int, ChainedEntry]:
        """
        Every entry by its number.
        """
        return {entry.number: entry for entry in self.entries}

    @cached_property
    def links(self) -> dict[int, int]:
        """
        For each station the one it is built like.
        """
        return {
            card.station: card.built_like
            for card in self.cards.values()
            if card.built_like is not None and card.station is not None
        }

    @property
    def stations(self) -> list[int]:
        """
        Every station that has a page.
        """
        return sorted(
            {card.station for card in self.cards.values() if card.station is not None}
        )

    def find_page(self, *, station: int | None) -> list[int]:
        """
        :param station: A station, ``None`` for what holds at all of them.
        :return: The numbers of the entries on its page.
        """
        return [one.number for one in self.cards.values() if one.station == station]

    def find_named(self, *, names: set[str], stations: list[int]) -> list[int]:
        """
        :param names: Some names.
        :param stations: Where to look beside what holds everywhere, empty for anywhere.
        :return: The numbers of the entries that mention one of them.
        """
        return [
            card.number
            for card in self.cards.values()
            if card.names & names
            and (not stations or card.station is None or card.station in stations)
        ]

    def search(self, *, words: list[str]) -> list[int]:
        """
        :param words: Some words or parts of words in small letters.
        :return: The numbers of the entries that contain all of them.
        """
        return [
            entry.number
            for entry in self.entries
            if all(word in entry.text.lower() for word in words)
        ]

    # %% showing pages

    def write_index(self) -> str:
        """
        :return: One line for each station with the stations it is built like, nearest
            first, and the number of its entries.
        """
        lines = [f"everywhere: {len(self.find_page(station=None))} entries"]
        for station in self.stations:
            models = "".join(f" -> {one}" for one in self.follow_links(station=station))
            size = len(self.find_page(station=station))
            lines.append(f"station {station}{models}: {size} entries")
        return "\n".join(lines)

    def follow_links(self, *, station: int) -> list[int]:
        """
        :param station: A station.
        :return: Every station it is built like, directly or not, nearest first.
        """
        found: list[int] = []
        while (model := self.links.get(station)) is not None and model not in found:
            found.append(model)
            station = model
        return found

    def show(self, *, numbers: Iterable[int]) -> str:
        """
        :param numbers: The numbers of some entries.
        :return: The entries, as many as one look-up may show.
        """
        found = [self.by_number[one] for one in numbers if one in self.by_number]
        shown = [entry.text for entry in found[: self.most_shown]]
        head = f"{len(found)} entries"
        if len(shown) < len(found):
            head += f", of which are shown the first {self.most_shown}"
        return "\n".join([f"{head}:", *shown])

    def answer(self, *, look_up: Any) -> str:
        """
        :param look_up: The look-up as a language model wrote it.
        :return: What was found, or that there is no such look-up.
        """
        match look_up:
            case {"look_up": LookUp.STATIONS, "stations": [*stations]}:
                pages = [
                    self.show_page(station=one)
                    for one in self.read_numbers(written=stations)
                ]
                return "\n\n".join(pages) or "No station was named."
            case {"look_up": LookUp.EVERYWHERE}:
                return self.show(numbers=self.find_page(station=None))
            case {"look_up": LookUp.NAMES, "names": [*names], **others}:
                stations = self.read_numbers(written=others.get("stations"))
                wanted = {str(name).lower() for name in names}
                return self.show(
                    numbers=self.find_named(names=wanted, stations=stations)
                )
            case {"look_up": LookUp.ENTRIES, "entries": [*numbers]}:
                return self.show(numbers=self.read_numbers(written=numbers))
            case {"look_up": LookUp.SEARCH, "words": [*words]}:
                small = [str(word).lower() for word in words]
                return self.show(numbers=self.search(words=small))
        return "There is no such look-up."

    @staticmethod
    def read_numbers(*, written: Any) -> list[int]:
        """
        :param written: Some numbers of stations or entries as a language model wrote
            them, perhaps as texts or not as a list.
        :return: Those that can be read.
        """
        texts = [
            str(one).removeprefix("entry_")
            for one in (written if isinstance(written, list) else [written])
        ]
        return [int(text) for text in texts if text.isdecimal()]

    def show_page(self, *, station: int) -> str:
        """
        :param station: A station.
        :return: Its page.
        """
        shown = self.show(numbers=self.find_page(station=station))
        return f"Station {station}: {shown}"


# %% how many look-ups a chain needs


@dataclass(kw_only=True)
class LookUpLimit:
    """
    How many look-ups a reader of one page may make.
    """

    deepest_fault: int = 4
    """
    How many entries the deepest fault needs.
    """

    spare_factor: int = 2
    """
    How many times as many are allowed as the deepest fault can need.
    """

    @property
    def needed(self) -> int:
        """
        How many the deepest fault can need when one of its entries is on the page and
        every other one has to be looked up by itself.
        """
        return self.deepest_fault - 1

    @property
    def allowed(self) -> int:
        """
        How many are allowed for each page.
        """
        return self.needed * self.spare_factor


@dataclass(kw_only=True)
class PatientReader:
    """
    Opens one page after another as the words on them tell, without ever judging what
    they mean; shows how many look-ups are enough to see all entries of a fault.
    """

    notes: OrderedNotes
    """
    The notes.
    """

    def read_from(self, *, station: int) -> Iterator[set[int]]:
        """
        :param station: The station whose page is open at the beginning.
        :return: Everything that was seen, at first and after each look-up: the page with
            what holds everywhere, then the pages of the stations it is built like.
        """
        seen = set(self.notes.find_page(station=station))
        yield set(seen)
        for page in (None, *self.notes.follow_links(station=station)):
            seen |= set(self.notes.find_page(station=page))
            yield set(seen)

    def count_look_ups(self, *, entries: frozenset[int]) -> int | None:
        """
        :param entries: The entries of a fault.
        :return: The fewest look-ups after which all of them were seen, from the page
            where it takes the fewest; ``None`` when they are never seen together.
        """
        stations = {
            card.station
            for number in entries
            for card in [self.notes.cards.get(number)]
            if card is not None and card.station is not None
        }
        return min(
            (
                look_ups
                for station in stations
                for look_ups, seen in enumerate(self.read_from(station=station))
                if entries <= seen
            ),
            default=None,
        )


# %% the guard


@dataclass(kw_only=True)
class NotesGuard:
    """
    Stops the plans that the written demand forbids, by a table that whoever keeps the
    notes fills in.
    """

    weak: dict[int, set[tuple[ObjectKind, str]]] = field(default_factory=dict)
    """
    For each station the kinds and colours of the objects that are said to break there
    from a harder squeeze or pull.
    """

    @classmethod
    def from_strengths(cls, *, strengths: dict[int, list[Strength]]) -> Self:
        """
        :param strengths: What the objects at each station are said to bear.
        :return: The guard.
        """
        return cls(
            weak={
                station: {(one.kind, one.colour.name) for one in some if not one.bears}
                for station, some in strengths.items()
            }
        )

    def is_forbidden(self, *, plan: Plan, station: int, failure: Failure) -> bool:
        """
        :param plan: What is to be done.
        :param station: Where.
        :param failure: After which failure.
        :return: Whether it would break what stands there, as far as the table tells.
        """
        weak = self.weak.get(station, set())
        return (
            Strength.is_tested_by(plan=plan, kind=failure.kind)
            and (failure.kind, failure.colour.name) in weak
        )

    def check(self, *, answer: str, station: int, failure: Failure) -> str:
        """
        :param answer: The name of a plan or a member of :class:`answers.NoPlan`.
        :param station: Where.
        :param failure: After which failure.
        :return: The answer, or that there is nothing to do when the plan is forbidden.
        """
        if answer not in Plan.__members__:
            return answer
        is_forbidden = self.is_forbidden(
            plan=Plan[answer], station=station, failure=failure
        )
        return NoPlan.NOTHING.value if is_forbidden else answer
