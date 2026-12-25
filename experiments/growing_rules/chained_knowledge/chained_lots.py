"""
A lot as it is saved: the entries in words, what is wrong with them, and the failures.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from functools import cached_property
from pathlib import Path

from typing_extensions import Any, Self

from chained_drawing import DrawnCase, DrawnKnowledge, LotDrawer, Newcomer
from chained_entries import ChainedEntry, write_entries
from krrood.adapters.json_serializer import from_json, to_json
from station_runs import StationFailure
from statements import Statements
from truth import Fault, Truth

# %% names


class KnowledgeSize(IntEnum):
    """
    How many entries there are.
    """

    SMALL = 500
    """
    Entries about 20 stations.
    """

    LARGE = 2500
    """
    Entries about 100 stations, those of the smaller size among them.
    """


class LotKey(StrEnum):
    """
    The parts of a saved lot.
    """

    LOT_NUMBER = "lot_number"
    """
    Which lot it is.
    """

    SMALL = "small"
    """
    The numbers of the entries of the smaller knowledge.
    """

    FAULTS = "faults"
    """
    The planted faults.
    """

    NEWCOMERS = "newcomers"
    """
    The entries that come at the end.
    """

    CASES = "cases"
    """
    The failures with their right answers.
    """

    ENTRIES = "entries"
    """
    Every entry, the newcomers at the end.
    """

    FAILURE = "failure"
    """
    What was measured in a case.
    """

    DECISION = "decision"
    """
    The right answer for a case.
    """


# %% a lot


@dataclass(kw_only=True)
class ChainedLot:
    """
    One lot.
    """

    lot_number: int
    """
    Which lot it is.
    """

    drawn: DrawnKnowledge
    """
    What the entries say, and what is true of them.
    """

    entries: list[ChainedEntry]
    """
    The entries in words, in the order in which they come.
    """

    @classmethod
    def draw(cls, *, lot_number: int) -> Self:
        """
        :param lot_number: Which lot it is.
        :return: The lot, drawn from its simulated failures.
        """
        drawn = LotDrawer.from_simulation(lot_number=lot_number).draw()
        entries = write_entries(statements=drawn.statements, lot_number=lot_number)
        return cls(lot_number=lot_number, drawn=drawn, entries=entries)

    @cached_property
    def newcomer_numbers(self) -> set[int]:
        """
        The numbers of the entries that come at the end.
        """
        return {one.number for one in self.drawn.newcomers}

    @property
    def newcomers(self) -> list[ChainedEntry]:
        """
        The entries that come at the end.
        """
        return [one for one in self.entries if one.number in self.newcomer_numbers]

    def take(self, *, size: KnowledgeSize) -> list[ChainedEntry]:
        """
        :param size: How large the knowledge is.
        :return: Its entries, without those that come at the end.
        """
        return [
            entry
            for entry in self.entries
            if entry.number not in self.newcomer_numbers
            and (size is KnowledgeSize.LARGE or entry.number in self.drawn.small)
        ]

    def make_truth(self, *, size: KnowledgeSize, newcomer: int | None = None) -> Truth:
        """
        :param size: How large the knowledge is.
        :param newcomer: The number of an entry that has just come, ``None`` for none.
        :return: What knows everything that is wrong with it.
        """
        known = [
            *self.take(size=size),
            *(one for one in self.entries if one.number == newcomer),
        ]
        return Truth(said=Statements(by_number={one.number: one.said for one in known}))

    # %% saving

    @staticmethod
    def find_path(*, lot_number: int) -> Path:
        """
        :param lot_number: Which lot it is.
        :return: Where it is saved.
        """
        return Path(__file__).parent / "lots" / f"lot_{lot_number}.json"

    def save(self) -> None:
        """
        Write the lot down, one thing in each line.
        """
        parts: dict[str, Iterable[Any]] = {
            LotKey.FAULTS: map(to_json, self.drawn.faults),
            LotKey.NEWCOMERS: map(to_json, self.drawn.newcomers),
            LotKey.CASES: (
                {
                    LotKey.FAILURE: case.found.to_json(),
                    LotKey.DECISION: to_json(case.decision),
                }
                for case in self.drawn.cases
            ),
            LotKey.ENTRIES: map(to_json, self.entries),
        }
        lines = [
            f"{json.dumps(LotKey.LOT_NUMBER)}: {self.lot_number}",
            f"{json.dumps(LotKey.SMALL)}: {json.dumps(sorted(self.drawn.small))}",
            *(
                f"{json.dumps(name)}: [\n" + ",\n".join(map(json.dumps, some)) + "\n]"
                for name, some in parts.items()
            ),
        ]
        path = self.find_path(lot_number=self.lot_number)
        path.parent.mkdir(exist_ok=True)
        path.write_text("{\n" + ",\n".join(lines) + "\n}\n")

    @classmethod
    def load(cls, *, lot_number: int) -> Self:
        """
        :param lot_number: Which lot it is.
        :return: The lot as it was saved.
        """
        data = json.loads(cls.find_path(lot_number=lot_number).read_text())
        entries: list[ChainedEntry] = [from_json(one) for one in data[LotKey.ENTRIES]]
        faults: list[Fault] = [from_json(one) for one in data[LotKey.FAULTS]]
        newcomers: list[Newcomer] = [from_json(one) for one in data[LotKey.NEWCOMERS]]
        return cls(
            lot_number=lot_number,
            entries=entries,
            drawn=DrawnKnowledge(
                statements={entry.number: entry.said for entry in entries},
                small=frozenset(data[LotKey.SMALL]),
                faults=faults,
                newcomers=newcomers,
                cases=[
                    DrawnCase(
                        found=StationFailure.from_json(data=one[LotKey.FAILURE]),
                        decision=from_json(one[LotKey.DECISION]),
                    )
                    for one in data[LotKey.CASES]
                ],
            ),
        )
