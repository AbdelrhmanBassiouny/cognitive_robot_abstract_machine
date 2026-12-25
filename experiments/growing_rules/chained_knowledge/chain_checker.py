"""
Finds the faults among entries that were written as Python or as rules.

It shares no code with the programs that decide what is true of the drawn entries.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cached_property

from answers import Alarm, FaultKind
from areas import Area, Members, NamedArea
from failures import ObjectKind, Plan
from named_conditions import NamedCondition, Topic
from statements import CodeWord, Strength
from written_entries import Saying, WrittenEntry

# %% what holds at one station


@dataclass(kw_only=True, frozen=True)
class HeldSaying:
    """
    Something an entry concludes that also holds at the station in question.
    """

    chain: tuple[int, ...]
    """
    The links that lead to the entry, and the entry.
    """

    saying: Saying
    """
    What it concludes.
    """

    areas: list[NamedArea]
    """
    When it does.
    """

    @property
    def number(self) -> int:
        """
        The number of the entry.
        """
        return self.chain[-1]


@dataclass(kw_only=True, frozen=True)
class ReachedArea:
    """
    Failures of which something is concluded, and the entries that conclude it.
    """

    area: Area
    """
    The failures.
    """

    chain: tuple[int, ...] = ()
    """
    The entries that were needed, one of them perhaps twice.
    """

    @cached_property
    def entries(self) -> frozenset[int]:
        """
        Each of these entries once.
        """
        return frozenset(self.chain)

    def meet(self, *, other: ReachedArea) -> ReachedArea | None:
        """
        :param other: Another area with its entries.
        :return: What is in both, with the entries of both; ``None`` for nothing.
        """
        both = self.area.meet(other=other.area)
        if both is None:
            return None
        return ReachedArea(area=both, chain=self.chain + other.chain)


@dataclass(kw_only=True, frozen=True)
class Piece:
    """
    One area on the way to a conclusion, before anything is put together.
    """

    chain: tuple[int, ...]
    """
    The entries that lead to it.
    """

    area: Area
    """
    The area.
    """

    is_exception: bool = False
    """
    Whether the way goes only outside of it.
    """


@dataclass(kw_only=True)
class StationKnowledge:
    """
    Everything that holds at one station.
    """

    entries: dict[int, WrittenEntry]
    """
    All entries by number.
    """

    station: int
    """
    The station.
    """

    links: dict[int, int]
    """
    For every station that is built like another one, the number of the entry that says
    so.
    """

    by_station: dict[int | None, list[int]]
    """
    The numbers of the entries about each station.
    """

    areas: dict[int, list[list[NamedArea]]]
    """
    For every entry when it concludes each of its sayings.
    """

    reached: dict[tuple[str, bool, bool], list[ReachedArea]] = field(
        default_factory=dict
    )
    """
    What :meth:`find_reached` found so far.
    """

    @cached_property
    def places(self) -> list[tuple[int | None, tuple[int, ...]]]:
        """
        Every station whose entries hold here, nearest first, with the links to it.
        """
        found: list[tuple[int | None, tuple[int, ...]]] = [(self.station, ())]
        while (link := self.links.get(found[-1][0])) is not None:
            _, before = found[-1]
            if link in before:
                break
            found.append((self.entries[link].model, (*before, link)))
        return [*found, (None, ())]

    @cached_property
    def held(self) -> dict[str, list[HeldSaying]]:
        """
        What is concluded here about each subject.
        """
        found: dict[str, list[HeldSaying]] = {}
        for place, links in self.places:
            for number in self.by_station.get(place, []):
                entry = self.entries[number]
                # The exceptions of a link are about strengths and are held apart.
                if entry.model is not None:
                    continue
                for saying, areas in zip(entry.sayings, self.areas[number]):
                    held = HeldSaying(
                        chain=(*links, number), saying=saying, areas=areas
                    )
                    found.setdefault(saying.subject, []).append(held)
        return found

    @cached_property
    def strengths(self) -> dict[bool, list[ReachedArea]]:
        """
        Which objects are said to bear the harder squeeze or pull and which not, without
        what a nearer link takes back.
        """
        found: dict[bool, list[ReachedArea]] = {True: [], False: []}
        taken_back: list[Area] = []
        for place, links in self.places:
            exceptions: list[Area] = []
            for number in self.by_station.get(place, []):
                entry = self.entries[number]
                for saying, areas in zip(entry.sayings, self.areas[number]):
                    if saying.subject != Topic.BEARS_HARDER:
                        continue
                    own = [one.area for one in areas]
                    if entry.model is not None:
                        exceptions += own
                    found[saying.value] += [
                        ReachedArea(area=left, chain=(*links, number))
                        for one in own
                        for left in one.leave_out(others=taken_back)
                    ]
            taken_back += exceptions
        return found

    @cached_property
    def held_strengths(self) -> list[HeldSaying]:
        """
        Everything that is said about strengths, that of the nearest station first; what
        a link says comes with its station.
        """
        return [
            HeldSaying(chain=(*links, number), saying=saying, areas=areas)
            for place, links in self.places
            for number in self.by_station.get(place, [])
            for saying, areas in zip(self.entries[number].sayings, self.areas[number])
            if saying.subject == Topic.BEARS_HARDER
        ]

    # %% following names

    def find_reached(
        self, *, name: str, value: bool, is_free: bool
    ) -> list[ReachedArea]:
        """
        :param name: A name or the strength of objects.
        :param value: What has to be concluded about it.
        :param is_free: Whether something of which nothing is known counts as possible.
        :return: The failures of which it is concluded.
        """
        if name == Topic.BEARS_HARDER:
            return [ReachedArea(area=Area())] if is_free else self.strengths[value]
        key = (name, value, is_free)
        if key not in self.reached:
            # A name that needs itself is not concluded.
            self.reached[key] = []
            rules = [one for one in self.held.get(name, []) if one.saying.value]
            if not rules and is_free:
                self.reached[key] = [ReachedArea(area=Area())]
            else:
                self.reached[key] = [
                    way
                    for rule in rules
                    for way in self.find_ways(held=rule, is_free=is_free)
                ]
        return self.reached[key]

    def find_exceptions(self, *, name: str) -> list[HeldSaying]:
        """
        :param name: A name.
        :return: What takes it back here.
        """
        return [one for one in self.held.get(name, []) if one.saying.value is False]

    def find_ways(self, *, held: HeldSaying, is_free: bool) -> list[ReachedArea]:
        """
        :param held: Something that is concluded here.
        :param is_free: As for :meth:`find_reached`.
        :return: The failures of which it is concluded, without those for which an
            exception takes it back.
        """
        found = []
        for one in held.areas:
            ways = [ReachedArea(area=one.area, chain=held.chain)]
            for need in one.needed:
                others = self.find_reached(
                    name=need.name, value=need.value, is_free=is_free
                )
                met = (way.meet(other=other) for way in ways for other in others)
                ways = [way for way in met if way is not None]
            found += ways
        exceptions = [
            one.area
            for exception in self.find_exceptions(name=held.saying.subject)
            for one in exception.areas
        ]
        if not exceptions:
            return found
        return [
            ReachedArea(area=left, chain=way.chain)
            for way in found
            for left in way.area.leave_out(others=exceptions)
        ]

    # %% why something is never concluded

    def find_raw_ways(
        self, *, held: HeldSaying, before: tuple[int, ...] = ()
    ) -> Iterator[list[Piece]]:
        """
        :param held: Something that is concluded here.
        :param before: The entries that led to it.
        :return: Every way to it with all its pieces, also the impossible ways.
        """
        chain = (*before, *held.chain)
        exceptions = [
            Piece(chain=exception.chain, area=one.area, is_exception=True)
            for exception in self.find_exceptions(name=held.saying.subject)
            for one in exception.areas
        ]
        for one in held.areas:
            parts: list[list[list[Piece]]] = [
                [[Piece(chain=chain, area=one.area), *exceptions]]
            ]
            for need in one.needed:
                rules = [
                    rule
                    for rule in self.held.get(need.name, [])
                    if rule.saying.value and rule.number not in chain
                ]
                if need.name == Topic.BEARS_HARDER or not rules:
                    continue
                parts.append(
                    [
                        way
                        for rule in rules
                        for way in self.find_raw_ways(held=rule, before=chain)
                    ]
                )
            for chosen in itertools.product(*parts):
                yield [piece for part in chosen for piece in part]

    def explain(self, *, held: HeldSaying) -> CheckedFault:
        """
        :param held: Something that is never concluded here.
        :return: The fewest entries that show it.
        """
        ways = list(self.find_raw_ways(held=held))
        possible = [way for way in ways if self.is_possible(pieces=tuple(way))]
        if possible or not ways:
            # Only names that need themselves stand in the way.
            return CheckedFault(
                kind=FaultKind.NEVER_APPLIES,
                ends=frozenset({held.number}),
                entries=frozenset(held.chain).union(
                    *(one.chain for way in possible for one in way)
                ),
            )
        reasons = [self.find_smallest_reason(pieces=pieces) for pieces in ways]
        is_covered = any(one.is_exception for reason in reasons for one in reason)
        return CheckedFault(
            kind=FaultKind.COVERED if is_covered else FaultKind.NEVER_APPLIES,
            ends=min(
                (
                    frozenset(
                        [one.chain[-1] for one in reason if one.is_exception]
                        + (
                            [held.number]
                            if any(one.is_exception for one in reason)
                            else [one.chain[-1] for one in reason]
                        )
                    )
                    for reason in reasons
                ),
                key=len,
            ),
            entries=frozenset(
                {held.number}.union(
                    *(one.chain for reason in reasons for one in reason)
                )
            ),
        )

    @classmethod
    def find_smallest_reason(cls, *, pieces: list[Piece]) -> tuple[Piece, ...]:
        """
        :param pieces: The pieces of a way that no failure can go.
        :return: Those with the fewest entries that no failure can go either.
        """
        candidates = [
            some
            for size in range(1, len(pieces) + 1)
            for some in itertools.combinations(pieces, size)
            if size <= 3 or size == len(pieces)
        ]
        candidates.sort(
            key=lambda some: len(set().union(*(piece.chain for piece in some)))
        )
        return next(some for some in candidates if not cls.is_possible(pieces=some))

    @staticmethod
    def is_possible(*, pieces: tuple[Piece, ...]) -> bool:
        """
        :param pieces: Some pieces of a way.
        :return: Whether a failure can go through all of them.
        """
        area: Area | None = Area()
        for piece in pieces:
            if area is not None and not piece.is_exception:
                area = area.meet(other=piece.area)
        if area is None:
            return False
        exceptions = [piece.area for piece in pieces if piece.is_exception]
        return bool(area.leave_out(others=exceptions))


# %% everything together


@dataclass(kw_only=True, frozen=True)
class CheckedFault:
    """
    A fault among the written entries.
    """

    kind: FaultKind
    """
    What is wrong.
    """

    ends: frozenset[int]
    """
    The entries that clash.
    """

    entries: frozenset[int]
    """
    The fewest entries that show it.
    """

    @property
    def alarm(self) -> Alarm:
        """
        The fault as every solution reports it.
        """
        return Alarm(kind=self.kind, entries=self.entries)


@dataclass(kw_only=True)
class ChainChecker:
    """
    Looks for every fault among written entries.
    """

    entries: dict[int, WrittenEntry]
    """
    The entries by number.
    """

    @cached_property
    def links(self) -> dict[int, int]:
        """
        For every station that is built like another one, the first entry that says so.
        """
        found: dict[int, int] = {}
        for number, entry in sorted(self.entries.items()):
            if entry.model is not None:
                found.setdefault(entry.station, number)
        return found

    @cached_property
    def by_station(self) -> dict[int | None, list[int]]:
        """
        The numbers of the entries about each station.
        """
        found: dict[int | None, list[int]] = {}
        for number, entry in self.entries.items():
            found.setdefault(entry.station, []).append(number)
        return found

    @cached_property
    def areas(self) -> dict[int, list[list[NamedArea]]]:
        """
        For every entry when it concludes each of its sayings.
        """
        return {
            number: [
                NamedArea.from_condition(condition=saying.condition)
                for saying in entry.sayings
            ]
            for number, entry in self.entries.items()
        }

    @cached_property
    def stations(self) -> list[int]:
        """
        Every station that is mentioned.
        """
        models = {self.entries[link].model for link in self.links.values()}
        return sorted((set(self.by_station) | models) - {None})

    @cached_property
    def knowledge(self) -> dict[int, StationKnowledge]:
        """
        What holds at each station.
        """
        return {
            station: StationKnowledge(
                entries=self.entries,
                station=station,
                links=self.links,
                by_station=self.by_station,
                areas=self.areas,
            )
            for station in self.stations
        }

    def find_faults(self) -> list[CheckedFault]:
        """
        :return: Everything that is wrong and does not only follow from another fault.
        """
        found: dict[tuple[FaultKind, frozenset[int]], CheckedFault] = {}
        for fault in itertools.chain(
            self.find_unusable(),
            *(self.find_clashes(known=known) for known in self.knowledge.values()),
        ):
            key = (fault.kind, fault.ends)
            if key not in found or len(fault.entries) < len(found[key].entries):
                found[key] = fault
        return [
            one
            for one in sorted(found.values(), key=lambda one: sorted(one.entries))
            if not any(other.entries < one.entries for other in found.values())
        ]

    def find_unusable(self) -> Iterator[CheckedFault]:
        """
        :return: Every rule that no failure at any station can make apply.
        """
        held: dict[tuple[int, str], list[tuple[StationKnowledge, HeldSaying]]] = {}
        for known in self.knowledge.values():
            for subject, sayings in known.held.items():
                for one in sayings:
                    if subject == Topic.BEARS_HARDER or one.saying.value is False:
                        continue
                    held.setdefault((one.number, subject), []).append((known, one))
        for places in held.values():
            if any(known.find_ways(held=one, is_free=True) for known, one in places):
                continue
            yield min(
                (known.explain(held=one) for known, one in places),
                key=lambda fault: len(fault.entries),
            )

    def find_clashes(self, *, known: StationKnowledge) -> Iterator[CheckedFault]:
        """
        :param known: What holds at a station.
        :return: Its contradictions and forbidden plans.
        """
        for one, other in itertools.product(*known.strengths.values()):
            both = one.meet(other=other)
            if both is not None:
                yield CheckedFault(
                    kind=FaultKind.CONTRADICTION,
                    ends=frozenset({one.chain[-1], other.chain[-1]}),
                    entries=both.entries,
                )
        plans = [
            (one, way)
            for one in known.held.get(Topic.PLAN, [])
            for way in known.find_ways(held=one, is_free=False)
        ]
        for one, way in plans:
            yield from self.find_forbidden(known=known, held=one, way=way)
        for (one, way), (other, other_way) in itertools.combinations(plans, 2):
            if one.saying.value is other.saying.value:
                continue
            both = way.meet(other=other_way)
            if both is not None:
                yield CheckedFault(
                    kind=FaultKind.CONTRADICTION,
                    ends=frozenset({one.number, other.number}),
                    entries=both.entries,
                )

    def find_forbidden(
        self, *, known: StationKnowledge, held: HeldSaying, way: ReachedArea
    ) -> Iterator[CheckedFault]:
        """
        :param known: What holds at a station.
        :param held: A rule that leads to a plan there.
        :param way: When it does.
        :return: Everything it would break.
        """
        for weak in known.strengths[False]:
            both = way.meet(other=weak)
            if both is None:
                continue
            kinds = both.area.ranges.get("kind", Members(members=frozenset(ObjectKind)))
            if any(
                Strength.is_tested_by(plan=held.saying.value, kind=kind)
                for kind in kinds.members
            ):
                yield CheckedFault(
                    kind=FaultKind.FORBIDDEN,
                    ends=frozenset({held.number, weak.chain[-1]}),
                    entries=both.entries,
                )
