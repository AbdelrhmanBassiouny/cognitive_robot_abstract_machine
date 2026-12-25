"""
Draws by lot what a fleet knows, with a fixed number of faults that build on each other.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from functools import cached_property

from answers import FaultKind
from case_chains import CaseBuilder, CaseOrder
from chains import Chain, ChainBuilder, Order, Subject
from chained_exceptions import NothingFitsError
from draft import (
    ConditionDrawer,
    Draft,
    Measurement,
    RuleFiller,
    make_harmful_plan,
    make_rule,
    state,
)
from entries import Limit
from failures import ObjectKind, Plan
from possible_failures import FailureShape
from station_runs import StationFailure, StationSimulation
from stations import Fleet
from statements import (
    CodeWord,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Strength,
)
from truth import Decision, Fault

# %% what comes out


@dataclass(kw_only=True, frozen=True)
class DrawnCase:
    """
    A failure with the right answer.
    """

    found: StationFailure
    """
    The simulated failure.
    """

    decision: Decision
    """
    What the entries lead to.
    """


@dataclass(kw_only=True, frozen=True)
class Newcomer:
    """
    An entry that comes when all others are there.
    """

    number: int
    """
    Its number.
    """

    fault: Fault | None
    """
    The fault it brings, ``None`` when it is right.
    """

    depth: int
    """
    How many entries the fault needs, or would need if the entry were wrong.
    """


@dataclass(kw_only=True)
class DrawnKnowledge:
    """
    Everything that was drawn for one lot, before it is put into words.
    """

    statements: dict[int, Statement]
    """
    What each entry says, by the number that everybody uses; the numbers follow the
    order in which the entries come.
    """

    small: frozenset[int]
    """
    The numbers of the entries of the smaller knowledge.
    """

    faults: list[Fault]
    """
    The planted faults.
    """

    newcomers: list[Newcomer]
    """
    The entries that come one at a time at the end.
    """

    cases: list[DrawnCase]
    """
    The simulated failures.
    """


# %% drawing


@dataclass(kw_only=True)
class LotDrawer:
    """
    Draws one lot.
    """

    lot_number: int
    """
    Which lot it is.
    """

    failures: list[StationFailure]
    """
    The simulated failures to choose from.
    """

    small_size: int = 500
    """
    How many entries the smaller knowledge has.
    """

    large_size: int = 2500
    """
    How many entries the larger knowledge has.
    """

    small_near_misses: int = 1
    """
    How many near misses the smaller knowledge has for each fault.
    """

    large_near_misses: int = 4
    """
    How many more the larger one has.
    """

    small_exception_share: int = 3
    """
    How many times as many near misses the smaller knowledge has about an exception that
    seems to cover a rule; exceptions are rare, and a search for them would find the
    faults otherwise.
    """

    large_exception_share: int = 6
    """
    The same for the larger one, which has more room for them.
    """

    attempts: int = 400
    """
    How often one thing is drawn again before the drawing gives up.
    """

    newcomers: dict[int, int] = field(default_factory=dict)
    """
    The numbers of the entries that come later in the draft, with the depth of each.
    """

    @cached_property
    def draws(self) -> random.Random:
        """
        Where all lots come from.
        """
        return random.Random(f"chained knowledge, lot {self.lot_number}")

    @cached_property
    def fleet(self) -> Fleet:
        """
        The stations.
        """
        return Fleet(lot_number=self.lot_number)

    @cached_property
    def draft(self) -> Draft:
        """
        The statements so far.
        """
        return Draft(fleet=self.fleet, draws=self.draws)

    @cached_property
    def conditions(self) -> ConditionDrawer:
        """
        Draws limits and situations.
        """
        return ConditionDrawer(draws=self.draws)

    @cached_property
    def other_stations(self) -> list[int]:
        """
        The numbers of the stations only the larger knowledge is about.
        """
        return [one for one in self.fleet.stations if one not in self.fleet.small]

    @classmethod
    def from_simulation(cls, *, lot_number: int) -> LotDrawer:
        """
        :param lot_number: Which lot it is.
        :return: The drawer with the failures that were simulated for it.
        """
        simulation = StationSimulation(lot_number=lot_number)
        return cls(lot_number=lot_number, failures=simulation.load_failures())

    def draw(self) -> DrawnKnowledge:
        """
        :return: Everything of the lot.
        """
        self.draw_links()
        self.draw_general_names()
        self.draw_strengths()
        self.draw_general_plans()
        orders = Order.list_all()
        for order in orders:
            self.plant(order=order, stations=self.fleet.small)
        self.draw_cases()
        self.draw_newcomers()
        for stations, number, share in (
            (self.fleet.small, self.small_near_misses, self.small_exception_share),
            (self.other_stations, self.large_near_misses, self.large_exception_share),
        ):
            for order in orders:
                times = share if order.kind is FaultKind.COVERED else 1
                for _ in range(number * times):
                    self.plant(order=replace(order, is_right=True), stations=stations)
        self.draw_names()
        self.fill(stations=self.fleet.small, size=self.small_size)
        self.fill(stations=self.other_stations, size=self.large_size)
        return self.bring_into_order()

    # %% what is there from the beginning

    def draw_links(self) -> None:
        """
        Say of each station which one it is built like, and what is different there.
        """
        for station in self.fleet.stations.values():
            if station.model is None:
                continue
            others = self.fleet.stations[station.model].strengths
            self.draft.add(
                said=LinkStatement(
                    station=station.number,
                    model=station.model,
                    exceptions=tuple(
                        one for one in station.strengths if one not in others
                    ),
                )
            )

    def draw_strengths(self) -> None:
        """
        State some strengths: nine at the first station of a family; at the others a new
        one and some that are known, first of all what is not as at the first one.
        """
        for station in self.fleet.stations.values():
            stated = self.draft.find_stated(station=station.number)
            unknown = [
                one for one in station.strengths if (one.kind, one.colour) not in stated
            ]
            if station.model is None:
                chosen = self.draws.sample(unknown, min(9, len(unknown)))
            else:
                known = [one for one in station.strengths if one not in unknown]
                self.draws.shuffle(known)
                root = self.fleet.find_models(number=station.number)[-1]
                usual = self.fleet.stations[root].strengths
                known.sort(key=lambda one: one in usual)
                number = 2 if station.number in self.fleet.small else 3
                chosen = [
                    *self.draws.sample(unknown, min(1, len(unknown))),
                    *known[:number],
                ]
            for one in chosen:
                self.draft.add(said=state(station=station.number, strength=one))

    def draw_general_names(self) -> None:
        """
        Give names to limits that hold at all stations, and to some that use such names.
        """
        for measurement, number in {
            Measurement.CAMERAS_APART: 3,
            Measurement.FINGERS_OFF: 3,
            Measurement.ARM_SHAKING: 1,
            Measurement.HEIGHT_ON_PLACE: 1,
            Measurement.LOAD_IN_SMALL_LIFT: 1,
            Measurement.MOVED_WHEN_PUSHED: 1,
            Measurement.MOVED_WHEN_PULLED: 1,
        }.items():
            for place in range(number):
                self.draft.add(
                    said=make_rule(
                        station=None,
                        conclusion=self.draft.draw_new_word(station=None),
                        limits=(
                            self.conditions.draw_limit(
                                measurement=measurement, is_above=place % 2 == 0
                            ),
                        ),
                    )
                )
        inner = list(self.draft.find_words(stations=[]))
        for word in self.draws.sample(inner, 3):
            self.draft.add(
                said=make_rule(
                    station=None,
                    conclusion=self.draft.draw_new_word(station=None),
                    words=(word,),
                    colours=self.conditions.draw_colours(),
                )
            )

    def draw_general_plans(self) -> None:
        """
        Add rules for all stations: what to do with what bears a harder squeeze or pull,
        and with what has a name.
        """
        words = list(self.draft.find_words(stations=[]))
        for place in range(14):
            for _ in range(self.attempts):
                shape = self.conditions.draw_shape()
                asks_strength = place % 2 == 0
                rule = make_rule(
                    station=None,
                    conclusion=make_harmful_plan(kind=shape.kind)
                    if asks_strength
                    else self.conditions.draw_plan(kind=shape.kind),
                    shape=shape,
                    limits=self.conditions.draw_limits(shape=shape, number=2),
                    colours=()
                    if asks_strength
                    else self.conditions.draw_colours(most=1),
                    words=() if asks_strength else (self.draws.choice(words),),
                    bears=True if asks_strength else None,
                )
                if self.draft.add_if_right(new=[rule]):
                    break
            else:
                raise NothingFitsError(
                    lot_number=self.lot_number, wanted="a rule for all"
                )

    # %% chains

    def plant(self, *, order: Order, stations: list[int]) -> list[int]:
        """
        :param order: A fault or a near miss.
        :param stations: Where it may be.
        :return: The numbers of the new statements.
        """
        steps = 2 if order.depth > 1 else 0
        possible = [
            one for one in stations if len(self.fleet.find_models(number=one)) > steps
        ]
        builder = ChainBuilder(draft=self.draft, draws=self.draws)
        for _ in range(self.attempts):
            chain: Chain = builder.build(
                order=order, station=self.draws.choice(possible)
            )
            numbers = self.draft.add_if_right(new=chain.new, planted=chain.planted)
            if numbers is not None:
                return numbers
        raise NothingFitsError(lot_number=self.lot_number, wanted=str(order))

    def draw_cases(self) -> None:
        """
        Choose 48 failures, about four of each simulated station, and add what decides
        them.
        """
        builder = CaseBuilder(draft=self.draft, draws=self.draws)
        left = list(self.failures)
        orders = sorted(CaseOrder.list_all(), key=lambda one: -one.depth)
        for order in orders:
            self.draws.shuffle(left)
            left.sort(key=lambda one: self.count_cases(station=one.station))
            for found in left:
                if self.count_cases(station=found.station) >= 5:
                    continue
                if any(builder.add_case(order=order, found=found) for _ in range(15)):
                    left.remove(found)
                    break
            else:
                raise NothingFitsError(lot_number=self.lot_number, wanted=str(order))

    def count_cases(self, *, station: int) -> int:
        """
        :param station: The number of a station.
        :return: How many failures were chosen there.
        """
        return sum(case.station == station for case in self.draft.cases)

    def draw_newcomers(self) -> None:
        """
        Draw the entries that come later: for each depth one that brings a fault and one
        that is right; the last statement of a chain is the one that comes later.
        """
        chosen = {
            1: (FaultKind.NEVER_APPLIES, FaultKind.FORBIDDEN),
            2: (FaultKind.COVERED, FaultKind.CONTRADICTION, FaultKind.FORBIDDEN),
            3: (FaultKind.CONTRADICTION, FaultKind.NEVER_APPLIES, FaultKind.COVERED),
            4: (FaultKind.FORBIDDEN, FaultKind.COVERED, FaultKind.CONTRADICTION),
        }
        for depth, kinds in chosen.items():
            order = Order(
                kind=kinds[self.lot_number % len(kinds)],
                depth=depth,
                subject=list(Subject)[self.lot_number % 2],
            )
            for is_right in (False, True):
                numbers = self.plant(
                    order=replace(order, is_right=is_right), stations=self.fleet.small
                )
                self.newcomers[numbers[-1]] = depth

    # %% everything else

    def draw_names(self) -> None:
        """
        Give two more names at every station, some with an exception.
        """
        for station in self.fleet.stations:
            for _ in range(2):
                shape = self.conditions.draw_shape()
                word = self.draft.draw_new_word(station=station)
                known = list(
                    self.draft.find_words(
                        stations=self.fleet.find_models(number=station)
                    )
                )
                uses_name = self.draws.random() < 0.4
                limits = self.conditions.draw_limits(shape=shape, number=2)
                new: list[Statement] = [
                    make_rule(
                        station=station,
                        conclusion=word,
                        limits=limits[:1],
                        words=(self.draws.choice(known),) if uses_name else (),
                    )
                ]
                if self.draws.random() < 0.4 and len(limits) > 1:
                    conditions = replace(new[0].conditions, words=(), limits=limits[1:])
                    new.append(
                        ExceptionStatement(
                            station=station, word=word, conditions=conditions
                        )
                    )
                if (
                    station in self.fleet.small
                    and self.count(stations=self.fleet.small) + len(new)
                    > self.small_size
                ):
                    break
                self.draft.add_if_right(new=new)

    def count(self, *, stations: list[int]) -> int:
        """
        :param stations: Some stations.
        :return: How many entries are about them or about all stations, those that come
            later left out.
        """
        return len(
            set(self.draft.select(stations=stations).by_number) - set(self.newcomers)
        )

    def fill(self, *, stations: list[int], size: int) -> None:
        """
        :param stations: Where rules are added, always where the fewest entries are.
        :param size: How many entries there are to be at last, together with all that are
            about other stations.
        """
        others = [one for one in self.fleet.small if one not in stations]
        missing = size - self.count(stations=[*stations, *others])
        if missing < 0:
            raise NothingFitsError(
                lot_number=self.lot_number, wanted=f"{-missing} entries fewer"
            )
        numbers = {
            one: sum(said.station == one for said in self.draft.statements.values())
            for one in stations
        }
        fillers = {
            station: filler
            for station in stations
            if self.fleet.stations[station].model is None
            for filler in [
                RuleFiller(
                    draft=self.draft, family=self.draft.find_family(station=station)
                )
            ]
        }
        for _ in range(missing):
            station = min(stations, key=lambda one: (numbers[one], one))
            root = self.fleet.find_models(number=station)[-1]
            for _ in range(self.attempts):
                rule = self.draw_plain_rule(station=station, filler=fillers[root])
                if fillers[root].add_if_right(rule=rule):
                    break
            else:
                raise NothingFitsError(
                    lot_number=self.lot_number, wanted=f"a rule for station {station}"
                )
            numbers[station] += 1

    def draw_plain_rule(self, *, station: int, filler: RuleFiller) -> RuleStatement:
        """
        :param station: The number of a station.
        :param filler: Knows what is said about its family.
        :return: A rule that leads to a plan: one with limits, one that uses a name, one
            that asks what the object bears, or one for an object that bears its plan.
        """
        shape = self.conditions.draw_shape()
        way = self.draws.random()
        colours = self.conditions.draw_colours()
        if way < 0.2:
            bears = self.draws.random() < 0.6
            return make_rule(
                station=station,
                conclusion=make_harmful_plan(kind=shape.kind)
                if bears
                else Plan.CALL_A_PERSON,
                shape=shape,
                limits=self.conditions.draw_limits(shape=shape, number=2),
                bears=bears,
            )
        borne = [
            one.colour
            for one in self.fleet.stations[station].strengths
            if one.bears and one.kind is shape.kind
        ]
        if way < 0.4 and borne:
            return make_rule(
                station=station,
                conclusion=make_harmful_plan(kind=shape.kind),
                shape=shape,
                colours=(self.draws.choice(borne),),
                limits=self.conditions.draw_limits(shape=shape, number=2),
            )
        plan = self.conditions.draw_plan(kind=shape.kind)
        if way < 0.7:
            words = self.draft.find_words(
                stations=self.fleet.find_models(number=station)
            )
            return make_rule(
                station=station,
                conclusion=plan,
                shape=shape,
                colours=colours,
                limits=self.conditions.draw_limits(
                    shape=shape, number=self.draws.randint(0, 1)
                ),
                words=(self.draws.choice(list(words)),),
            )
        return make_rule(
            station=station,
            conclusion=plan,
            shape=shape,
            colours=colours,
            limits=self.conditions.draw_limits(
                shape=shape, number=self.draws.randint(1, 2)
            ),
        )

    # %% the order in which the entries come

    def bring_into_order(self) -> DrawnKnowledge:
        """
        :return: Everything with new numbers in a drawn order, in which the clashing
            entries of each fault with two or more entries lie at least a quarter of all
            entries apart, at both sizes.
        """
        everything = [one for one in self.draft.statements if one not in self.newcomers]
        in_small = {None, *self.fleet.small}
        small = [
            one for one in everything if self.draft.statements[one].station in in_small
        ]
        pairs = [
            tuple(fault.ends)
            for fault in self.draft.faults.values()
            if len(fault.ends) == 2 and not fault.ends & set(self.newcomers)
        ]
        places = {one: self.draws.random() for one in everything}
        while wrong := [
            pair
            for pair in pairs
            for numbers in (small, everything)
            if self.measure_distance(places=places, numbers=numbers, pair=pair) < 0.25
        ]:
            for pair in wrong:
                places |= {one: self.draws.random() for one in pair}
        ordered = sorted(everything, key=places.__getitem__)
        new = {old: place for place, old in enumerate([*ordered, *self.newcomers], 1)}
        renamed = {
            key: self.rename(fault=fault, new=new)
            for key, fault in self.draft.faults.items()
        }
        by_newcomer = {
            number: renamed[key]
            for key in renamed
            for number in key & set(self.newcomers)
        }
        failures = {id(one.failure): one for one in self.failures}
        return DrawnKnowledge(
            statements={
                new[old]: self.draft.statements[old]
                for old in [*ordered, *self.newcomers]
            },
            small=frozenset(new[one] for one in small),
            faults=[
                fault for key, fault in renamed.items() if not key & set(self.newcomers)
            ],
            newcomers=[
                Newcomer(number=new[old], fault=by_newcomer.get(old), depth=depth)
                for old, depth in self.newcomers.items()
            ],
            cases=[
                DrawnCase(
                    found=failures[id(case.failure)],
                    decision=replace(
                        case.decision,
                        entries=frozenset(new[one] for one in case.decision.entries),
                    ),
                )
                for case in self.draft.cases
            ],
        )

    @staticmethod
    def measure_distance(
        *, places: dict[int, float], numbers: list[int], pair: tuple[int, ...]
    ) -> float:
        """
        :param places: Where each entry comes, from 0 to 1.
        :param numbers: The entries that are there.
        :param pair: Two of them.
        :return: Which share of all entries lies between them.
        """
        first, last = sorted(places[one] for one in pair)
        return sum(first < places[one] <= last for one in numbers) / len(numbers)

    @staticmethod
    def rename(*, fault: Fault, new: dict[int, int]) -> Fault:
        """
        :param fault: A fault in the numbers of the draft.
        :param new: The new number for each old one.
        :return: The fault in the new numbers.
        """
        return replace(
            fault,
            ends=frozenset(new[one] for one in fault.ends),
            entries=frozenset(new[one] for one in fault.entries),
        )
