"""
Reads what a language model answers about chained knowledge, and says what is wrong with
an answer that cannot be used.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from typing_extensions import Any, Generic, TypeVar

from answers import Alarm, FaultKind
from chained_prompts import list_answers
from failures import Colour, ObjectKind
from krrood.patterns.called_positionally import called_positionally
from notes_desk import EntryCard

# %% the parts of an answer


class ReplyKey(StrEnum):
    """
    The keys that the prompts ask for.
    """

    FAULTS = "faults"
    KIND = "kind"
    ENTRIES = "entries"
    BECAUSE = "because"
    ANSWERS = "answers"
    FAILURE = "failure"
    ANSWER = "answer"
    CARDS = "cards"
    ENTRY = "entry"
    STATION = "station"
    BUILT_LIKE = "built_like"
    NAMES = "names"
    STATIONS = "stations"
    COLOUR = "colour"


@dataclass(kw_only=True, frozen=True)
class ReportedAlarm:
    """
    An alarm with the reason that was given for it.
    """

    alarm: Alarm
    """
    The alarm.
    """

    because: str
    """
    The reason.
    """


@dataclass(kw_only=True, frozen=True)
class GivenAnswer:
    """
    What was answered for a failure.
    """

    answer: str
    """
    The name of a plan or a member of :class:`answers.NoPlan`.
    """

    because: str
    """
    The reason.
    """


def read_number(*, written: Any) -> int | None:
    """
    :param written: The number of an entry, perhaps with the word before it.
    :return: The number, ``None`` when it is none.
    """
    text = str(written).removeprefix("entry_")
    return int(text) if text.isdecimal() else None


def read_reason(*, item: dict[str, Any]) -> str:
    """
    :param item: Something that was answered.
    :return: The reason that was given, or that there is none.
    """
    return str(item.get(ReplyKey.BECAUSE) or "no reason was given")


# %% reading

ItemT = TypeVar("ItemT")


@dataclass(kw_only=True)
class ReplyReader(ABC, Generic[ItemT]):
    """
    Reads one kind of answer, item by item, so that one wrong item spoils no other.
    """

    @property
    @abstractmethod
    def list_name(self) -> ReplyKey:
        """
        The key under which the items stand.
        """

    @abstractmethod
    def read_item(self, *, item: Any) -> ItemT | str:
        """
        :param item: One item as it was written.
        :return: The item, or what is wrong with it.
        """

    def find_missing(self, *, items: list[ItemT]) -> str | None:
        """
        :param items: Everything that could be read.
        :return: What is not there and has to be, ``None`` for nothing.
        """
        return None

    def read(self, *, reply: dict[str, Any] | None) -> list[ItemT]:
        """
        :param reply: An answer, ``None`` when there was none.
        :return: Every item that can be used.
        """
        return [one for one in self.read_items(reply=reply) if not isinstance(one, str)]

    def read_items(self, *, reply: dict[str, Any] | None) -> list[ItemT | str]:
        """
        :param reply: An answer, ``None`` when there was none.
        :return: Every item, or what is wrong with it.
        """
        items = (reply or {}).get(self.list_name)
        return [
            self.read_item(item=one)
            for one in (items if isinstance(items, list) else [])
        ]

    @called_positionally
    def find_fault(self, reply: dict[str, Any]) -> str | None:
        """
        :param reply: An answer.
        :return: What is wrong with it, ``None`` when nothing is.
        """
        if not isinstance(reply.get(self.list_name), list):
            return f'it has no list "{self.list_name}"'
        read = self.read_items(reply=reply)
        wrong = [one for one in read if isinstance(one, str)]
        missing = self.find_missing(
            items=[one for one in read if not isinstance(one, str)]
        )
        return "; ".join([*wrong, *([missing] if missing else [])]) or None


@dataclass(kw_only=True)
class AlarmReader(ReplyReader[ReportedAlarm]):
    """
    Reads the faults that somebody named.
    """

    known: set[int]
    """
    The numbers of the entries there are.
    """

    newcomer: int | None = None
    """
    The entry that has to be named in each fault, ``None`` for none.
    """

    most_entries: int = 6
    """
    How many entries an alarm may name.
    """

    @property
    def list_name(self) -> ReplyKey:
        return ReplyKey.FAULTS

    def read_item(self, *, item: Any) -> ReportedAlarm | str:
        match item:
            case {ReplyKey.KIND.value: kind, ReplyKey.ENTRIES.value: [_, *_] as named}:
                numbers = {read_number(written=one) for one in named}
            case _:
                return f'a fault needs "kind" and "entries": {item}'
        if kind not in {*FaultKind}:
            return f"there is no kind of fault {kind!r}"
        if not numbers <= self.known:
            return f"there is no such entry among {named}"
        if len(numbers) > self.most_entries:
            return f"{named} are more than {self.most_entries} entries"
        if self.newcomer is not None and self.newcomer not in numbers:
            return f"the new entry is not among {named}"
        return ReportedAlarm(
            alarm=Alarm(kind=FaultKind(kind), entries=frozenset(numbers)),
            because=read_reason(item=item),
        )


@dataclass(kw_only=True)
class AnswerReader(ReplyReader[tuple[int, GivenAnswer]]):
    """
    Reads what was answered for some failures.
    """

    numbers: set[int]
    """
    The numbers of the failures.
    """

    @property
    def list_name(self) -> ReplyKey:
        return ReplyKey.ANSWERS

    def read_item(self, *, item: Any) -> tuple[int, GivenAnswer] | str:
        match item:
            case {ReplyKey.FAILURE.value: number, ReplyKey.ANSWER.value: answer}:
                if number not in self.numbers:
                    return f"there is no failure {number}"
                if answer not in list_answers():
                    return f"{answer!r} is neither a plan nor one of the other answers"
                given = GivenAnswer(answer=str(answer), because=read_reason(item=item))
                return number, given
        return f'an answer needs "failure" and "answer": {item}'

    def find_missing(self, *, items: list[tuple[int, GivenAnswer]]) -> str | None:
        """
        Like :meth:`ReplyReader.find_missing`, but every failure needs an answer.
        """
        missing = self.numbers - {number for number, _ in items}
        return f"there is no answer for {sorted(missing)}" if missing else None


@dataclass(kw_only=True)
class CardReader(ReplyReader[EntryCard]):
    """
    Reads the cards of some entries.
    """

    numbers: set[int]
    """
    The numbers of these entries.
    """

    @property
    def list_name(self) -> ReplyKey:
        return ReplyKey.CARDS

    def read_item(self, *, item: Any) -> EntryCard | str:
        match item:
            case {
                ReplyKey.ENTRY.value: entry,
                ReplyKey.STATION.value: int() | None as station,
                **others,
            } if read_number(written=entry) in self.numbers:
                model, names = (
                    others.get(ReplyKey.BUILT_LIKE),
                    others.get(ReplyKey.NAMES) or [],
                )
                if not isinstance(model, int | None) or not isinstance(names, list):
                    return f"the card of {entry} has another form"
                return EntryCard(
                    number=read_number(written=entry),
                    station=station,
                    built_like=model,
                    names=frozenset(str(one).lower() for one in names),
                )
        return f"this is no card of one of the entries: {item}"

    def find_missing(self, *, items: list[EntryCard]) -> str | None:
        """
        Like :meth:`ReplyReader.find_missing`, but every entry needs a card.
        """
        missing = self.numbers - {card.number for card in items}
        return f"there is no card for {sorted(missing)}" if missing else None


@dataclass(kw_only=True)
class TableReader:
    """
    Reads what breaks at some stations.
    """

    stations: list[int]
    """
    The stations.
    """

    def read(
        self, *, reply: dict[str, Any] | None
    ) -> dict[int, set[tuple[ObjectKind, str]]]:
        """
        :param reply: An answer, ``None`` when there was none.
        :return: For each station what breaks there, as far as it can be read.
        """
        table = (reply or {}).get(ReplyKey.STATIONS)
        table = table if isinstance(table, dict) else {}
        return {
            station: set(self.read_objects(some=table.get(str(station))))
            for station in self.stations
        }

    @staticmethod
    def read_objects(*, some: Any) -> Iterable[tuple[ObjectKind, str]]:
        """
        :param some: What was written about one station.
        :return: The objects that can be read.
        """
        for one in some if isinstance(some, list) else []:
            match one:
                case {ReplyKey.KIND.value: kind, ReplyKey.COLOUR.value: colour} if (
                    kind in ObjectKind.__members__ and colour in Colour.__members__
                ):
                    yield ObjectKind[kind], colour

    @called_positionally
    def find_fault(self, reply: dict[str, Any]) -> str | None:
        """
        :param reply: An answer.
        :return: What is wrong with it, ``None`` when nothing is.
        """
        table = reply.get(ReplyKey.STATIONS)
        if not isinstance(table, dict):
            return f'it has no object "{ReplyKey.STATIONS}"'
        missing = [one for one in self.stations if str(one) not in table]
        if missing:
            return f"there is nothing about the stations {missing}"
        for station, some in table.items():
            read = list(self.read_objects(some=some))
            if not isinstance(some, list) or len(read) < len(some):
                return f"what stands about station {station} has another form"
        return None
