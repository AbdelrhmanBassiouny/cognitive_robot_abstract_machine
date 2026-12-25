"""
Knowledge while it is being drawn: nothing gets in that brings a fault nobody planted.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from enum import Enum

from typing_extensions import Self

from answers import FaultKind
from entries import Limit
from failures import Colour, Ending, Failure, ObjectKind, Plan
from possible_failures import FailureShape
from stations import Fleet
from statements import (
    CodeWord,
    Conditions,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statement,
    Statements,
    Strength,
    StrengthStatement,
)
from truth import Decision, Fault, Path, StationView, Truth

# %% the measurements that rules speak about


class Measurement(Enum):
    """
    The measurements that limits are put on: the lowest and the highest limit and the
    step between two limits, as they fit what the simulation gives.
    """

    CAMERAS_APART = (3.0, 34.0, 0.5)
    """
    How far the cameras disagree.
    """

    FINGERS_OFF = (1.0, 24.0, 0.5)
    """
    How far the fingers are off.
    """

    ARM_SHAKING = (1.0, 3.2, 0.1)
    """
    How much the wrist still shook above the cup.
    """

    SHAKING_AFTER_SWING = (3.0, 4.5, 0.1)
    """
    How much it shakes after a fast swing.
    """

    HEIGHT_ON_PLACE = (0.5, 12.0, 0.5)
    """
    How high something on the usual place is.
    """

    LOAD_IN_SMALL_LIFT = (0.5, 7.0, 0.1)
    """
    The weight in the small lift.
    """

    HAND_MOVED = (2.0, 90.0, 0.5)
    """
    How far the hand moved while pulling.
    """

    MOVED_WHEN_PUSHED = (1.5, 11.5, 0.5)
    """
    How far the handle went in.
    """

    MOVED_WHEN_PULLED = (4.5, 29.0, 0.5)
    """
    How far the handle came out.
    """

    WAY_LEFT_WHEN_TOUCHED = (2.0, 44.0, 0.5)
    """
    How far the hand still had to go.
    """

    @property
    def attribute_name(self) -> str:
        """
        The name of the attribute of a failure.
        """
        return self.name.lower()

    @property
    def lowest(self) -> float:
        """
        The lowest limit.
        """
        return self.value[0]

    @property
    def highest(self) -> float:
        """
        The highest limit.
        """
        return self.value[1]

    def round(self, *, value: float) -> float:
        """
        :param value: Any value.
        :return: The nearest limit that may be used.
        """
        step = self.value[2]
        inside = min(max(value, self.lowest), self.highest)
        return round(round(inside / step) * step, 1)

    @classmethod
    def find_measured(
        cls, *, kind: ObjectKind | None, ending: Ending | None
    ) -> list[Self]:
        """
        :param kind: What stands before the robot, ``None`` for anything.
        :param ending: How the try ended, ``None`` for any ending.
        :return: The measurements that are made in every such failure.
        """
        shapes = [
            shape
            for shape in FailureShape.every_known()
            if kind in (None, shape.kind) and ending in (None, shape.ending)
        ]
        return [
            one
            for one in cls
            if not any(one.attribute_name in shape.never_measured for shape in shapes)
        ]


def can_be_measured(*, path: Path) -> bool:
    """
    :param path: One way in which a rule comes to apply.
    :return: Whether there are failures in which everything it needs is measured.
    """
    if path.merged is None:
        return False
    chosen = {
        name: one.members
        for name, one in path.merged.items()
        if one.members is not None
    }
    measured = set(path.merged) - set(chosen)
    return any(
        shape.kind in chosen.get("kind", ObjectKind)
        and shape.ending in chosen.get("ending", Ending)
        and not measured & shape.never_measured
        for shape in FailureShape.every_known()
    )


# %% what is to come of a change


@dataclass(kw_only=True, frozen=True)
class PlantedFault:
    """
    A fault that is put in on purpose.
    """

    kind: FaultKind
    """
    What is wrong.
    """

    depth: int
    """
    How many entries are needed to see it.
    """

    ends: tuple[Statement, ...]
    """
    The clashing statements.
    """


@dataclass(kw_only=True, frozen=True)
class ProtectedCase:
    """
    A failure whose right answer is not to change any more.
    """

    station: int
    """
    Where it happened.
    """

    failure: Failure
    """
    What was measured.
    """

    decision: Decision
    """
    What the entries lead to.
    """


# %% the draft


@dataclass(kw_only=True)
class Draft:
    """
    The statements so far.
    """

    fleet: Fleet
    """
    The stations.
    """

    draws: random.Random
    """
    Where the lots come from.
    """

    statements: dict[int, Statement] = field(default_factory=dict)
    """
    The statements by a number that only the draft uses.
    """

    faults: dict[frozenset[int], Fault] = field(default_factory=dict)
    """
    The planted faults by the entries that show them.
    """

    cases: list[ProtectedCase] = field(default_factory=list)
    """
    The failures whose answers are fixed.
    """

    # %% looking things up

    def find_family(self, *, station: int) -> list[int]:
        """
        :param station: The number of a station.
        :return: All stations that have to do with it.
        """
        root = self.fleet.find_models(number=station)[-1]
        return self.fleet.find_built_like(number=root)

    def find_related(self, *, station: int) -> list[int]:
        """
        :param station: The number of a station.
        :return: Those it is built like, those built like it, and itself.
        """
        return [
            *self.fleet.find_models(number=station),
            *self.fleet.find_built_like(number=station)[1:],
        ]

    def select(self, *, stations: list[int]) -> Statements:
        """
        :param stations: Some stations.
        :return: What is said about them and about all stations.
        """
        wanted = {None, *stations}
        return Statements(
            by_number={
                number: said
                for number, said in self.statements.items()
                if said.station in wanted
            }
        )

    def find_words(self, *, stations: list[int]) -> dict[CodeWord, int]:
        """
        :param stations: Some stations.
        :return: The names that a rule there or for all stations gives, each with the
            number of such rules.
        """
        found: dict[CodeWord, int] = {}
        for said in self.select(stations=stations).by_number.values():
            if isinstance(said, RuleStatement) and isinstance(
                said.conclusion, CodeWord
            ):
                found[said.conclusion] = found.get(said.conclusion, 0) + 1
        return found

    def draw_new_word(self, *, station: int | None) -> CodeWord:
        """
        :param station: A station, ``None`` for all.
        :return: A name that means nothing there yet; at others it may.
        """
        related = (
            list(self.fleet.stations)
            if station is None
            else self.find_related(station=station)
        )
        known = self.find_words(stations=related)
        return self.draws.choice([word for word in CodeWord if word not in known])

    def find_stated(self, *, station: int) -> set[tuple[ObjectKind, Colour]]:
        """
        :param station: The number of a station.
        :return: The objects whose strength is stated there or at a related station.
        """
        found = set()
        for place in self.find_related(station=station):
            for said in self.statements.values():
                if said.station == place:
                    own = said.strengths
                    if isinstance(said, LinkStatement):
                        own = said.exceptions
                    found |= {(one.kind, one.colour) for one in own}
        return found

    # %% adding

    def add(self, *, said: Statement) -> int:
        """
        :param said: A statement that needs no check.
        :return: Its number.
        """
        number = max(self.statements, default=0) + 1
        self.statements[number] = said
        return number

    def add_if_right(
        self, *, new: list[Statement], planted: PlantedFault | None = None
    ) -> list[int] | None:
        """
        :param new: Statements that belong together.
        :param planted: The fault they are to bring, ``None`` for none.
        :return: Their numbers, ``None`` when they were not taken because something else
            than wanted came of them.
        """
        places = {said.station for said in new}
        stations = list(self.fleet.stations)
        if None not in places:
            stations = self.find_family(station=min(places))
        numbers = [self.add(said=said) for said in new]
        truth = Truth(said=self.select(stations=stations))
        if any(view.has_circle for view in truth.views.values()):
            self.remove(numbers=numbers)
            return None
        found = {
            one.entries: one
            for one in truth.find_faults(stations=stations)
            if one.entries not in self.faults
        }
        if self.is_wanted(
            truth=truth, found=list(found.values()), numbers=numbers, planted=planted
        ):
            self.faults |= found
            return numbers
        self.remove(numbers=numbers)
        return None

    def remove(self, *, numbers: list[int]) -> None:
        """
        :param numbers: The numbers of statements that brought no fault.
        """
        for number in numbers:
            del self.statements[number]

    def is_wanted(
        self,
        *,
        truth: Truth,
        found: list[Fault],
        numbers: list[int],
        planted: PlantedFault | None,
    ) -> bool:
        """
        :param truth: Knows the statements with the new ones.
        :param found: The faults that are new.
        :param numbers: The numbers of the new statements.
        :param planted: The fault that is wanted.
        :return: Whether exactly this came of the new statements.
        """
        if len(found) != (planted is not None):
            return False
        for fault in found:
            wanted = frozenset(self.find_number(said=said) for said in planted.ends)
            if (fault.kind, fault.depth, fault.ends) != (
                planted.kind,
                planted.depth,
                wanted,
            ):
                return False
            if fault.depth > 2 and len(self.find_places(numbers=fault.entries)) < 2:
                return False
        if not self.are_measurable(truth=truth, numbers=numbers, planted=planted):
            return False
        return all(
            truth.decide(station=case.station, failure=case.failure) == case.decision
            for case in self.cases
            if case.station in truth.views
        )

    def find_number(self, *, said: Statement) -> int:
        """
        :param said: One of the statements that are there.
        :return: Its number; of two that say the same each has its own.
        """
        [number] = [number for number, one in self.statements.items() if one is said]
        return number

    def find_places(self, *, numbers: frozenset[int]) -> set[int | None]:
        """
        :param numbers: The numbers of some statements.
        :return: The stations they are about, ``None`` for all stations.
        """
        return {self.statements[number].station for number in numbers}

    def are_measurable(
        self, *, truth: Truth, numbers: list[int], planted: PlantedFault | None
    ) -> bool:
        """
        :param truth: Knows the statements with the new ones.
        :param numbers: The numbers of the new statements.
        :param planted: The fault that is wanted.
        :return: Whether everything can be measured that the new rules need, and, where
            two rules contradict each other, that both need.
        """
        for number in numbers:
            said = self.statements[number]
            if not isinstance(said, (RuleStatement, ExceptionStatement)):
                continue
            view = truth.views[said.station or next(iter(truth.views))]
            paths = view.find_paths(number=number)
            is_impossible = planted and planted.kind is FaultKind.NEVER_APPLIES
            if not is_impossible and not any(
                can_be_measured(path=one) for one in paths
            ):
                return False
        if planted is None or planted.kind is not FaultKind.CONTRADICTION:
            return True
        one, other = (self.find_number(said=said) for said in planted.ends)
        if isinstance(self.statements[one], StrengthStatement):
            return True
        return any(
            can_be_measured(path=way.join(other=other_way))
            for view in truth.views.values()
            if {one, other} <= set(view.rules)
            for way in view.find_paths(number=one)
            for other_way in view.find_paths(number=other)
        )


# %% many plain rules at once


@dataclass(kw_only=True)
class RuleFiller:
    """
    Adds rules that lead to a plan, one by one; it is faster than the draft because it
    compares a new rule only with the plans that are there already.
    """

    draft: Draft
    """
    The draft, to which nothing else is added meanwhile.
    """

    family: list[int]
    """
    The stations of one family.
    """

    paths: dict[int, list[tuple[Plan, Path]]] = field(init=False)
    """
    For each station every way to a plan.
    """

    said: Statements = field(init=False)
    """
    What is said about the family.
    """

    def __post_init__(self) -> None:
        """
        Work out every way to a plan that is there already.
        """
        self.said = self.draft.select(stations=self.family)
        self.paths = {
            station: [
                (plan, path)
                for number, plan in view.plans.items()
                for path in view.find_possible_paths(number=number)
            ]
            for station in self.family
            for view in [StationView(said=self.said, station=station)]
        }

    def add_if_right(self, *, rule: RuleStatement) -> bool:
        """
        :param rule: A rule that leads to a plan at one station of the family.
        :return: Whether it was taken: when it can be used, contradicts nothing, is
            forbidden nowhere and changes no answer that is fixed.
        """
        number = max(self.draft.statements) + 1
        said = Statements(by_number=self.said.by_number | {number: rule})
        stations = self.draft.fleet.find_built_like(number=rule.station)
        found = {}
        for station in stations:
            view = StationView(said=said, station=station)
            paths = view.find_possible_paths(number=number)
            if not all(can_be_measured(path=path) for path in paths):
                return False
            if self.clashes(view=view, rule=rule, paths=paths):
                return False
            found[station] = [(rule.conclusion, path) for path in paths]
        if not found[rule.station]:
            return False
        for station, paths in found.items():
            self.paths[station] += paths
        self.said = said
        self.draft.statements[number] = rule
        return True

    def clashes(
        self, *, view: StationView, rule: RuleStatement, paths: list[Path]
    ) -> bool:
        """
        :param view: A station.
        :param rule: The new rule.
        :param paths: How it can come to apply there.
        :return: Whether something speaks against it.
        """
        weak = {
            (known.strength.kind, known.strength.colour): [known]
            for known in view.strengths
            if not known.strength.bears
        }
        numbers = [
            number for number in view.plans if view.said.by_number[number] is rule
        ]
        forbidden = Truth.find_forbidden(
            view=view, number=numbers[0], ways=paths, weak=weak
        )
        if any(True for _ in forbidden):
            return True
        if any(
            plan is not rule.conclusion and path.join(other=other).is_possible
            for path in paths
            for plan, other in self.paths[view.station]
        ):
            return True
        return any(
            Truth.can_reach(failure=case.failure, path=path)
            for case in self.draft.cases
            if case.station == view.station
            for path in paths
        )


# %% drawing conditions


@dataclass(kw_only=True)
class ConditionDrawer:
    """
    Draws limits and situations.
    """

    draws: random.Random
    """
    Where the lots come from.
    """

    def draw_shape(self, *, kind: ObjectKind | None = None) -> FailureShape:
        """
        :param kind: What is to stand before the robot, ``None`` for anything.
        :return: A kind of object with an ending that occurs often.
        """
        rare = FailureShape(kind=ObjectKind.CUP, ending=Ending.SEEMED_FINE)
        return self.draws.choice(
            [
                shape
                for shape in FailureShape.every_known()
                if shape != rare and kind in (None, shape.kind)
            ]
        )

    def draw_limit(
        self,
        *,
        measurement: Measurement,
        is_above: bool | None = None,
        lowest: float | None = None,
        highest: float | None = None,
    ) -> Limit:
        """
        :param measurement: What it is a limit of.
        :param is_above: Whether it is a lower bound, ``None`` for either.
        :param lowest: The lowest bound, ``None`` for the lowest possible.
        :param highest: The highest bound, ``None`` for the highest possible.
        :return: A limit.
        """
        lowest = measurement.lowest if lowest is None else lowest
        highest = measurement.highest if highest is None else highest
        width = highest - lowest
        return Limit(
            attribute_name=measurement.attribute_name,
            is_above=self.draws.random() < 0.5 if is_above is None else is_above,
            bound=measurement.round(
                value=lowest + width * self.draws.triangular(0.05, 0.95, 0.35)
            ),
        )

    def draw_limits(
        self,
        *,
        shape: FailureShape | None,
        number: int,
        without: tuple[str, ...] = (),
    ) -> tuple[Limit, ...]:
        """
        :param shape: The failures they are for, ``None`` for all.
        :param number: How many.
        :param without: The names of the measurements that are not to be used.
        :return: Limits on different measurements.
        """
        possible = Measurement.find_measured(
            kind=shape.kind if shape else None, ending=shape.ending if shape else None
        )
        usable = [one for one in possible if one.attribute_name not in without]
        chosen = self.draws.sample(usable, min(number, len(usable)))
        return tuple(self.draw_limit(measurement=one) for one in chosen)

    def draw_colours(self, *, most: int = 2) -> tuple[Colour, ...]:
        """
        :param most: The highest number of colours.
        :return: One or more colours.
        """
        number = self.draws.randint(1, most)
        return tuple(
            sorted(self.draws.sample(list(Colour), number), key=list(Colour).index)
        )

    def draw_plan(
        self, *, kind: ObjectKind | None, besides: tuple[Plan, ...] = ()
    ) -> Plan:
        """
        :param kind: What it is for, ``None`` for anything.
        :param besides: Plans that are not to be drawn.
        :return: A plan that breaks nothing.
        """
        cup_only, drawer_only = ("SLOW", "CHECK_PLACE"), ("PUSH_FIRST", "PULL_HARDER")
        foreign = {
            ObjectKind.CUP: drawer_only,
            ObjectKind.DRAWER: cup_only,
            None: (*cup_only, *drawer_only),
        }[kind]
        harmful = ("SQUEEZE", "PULL_HARDER")
        return self.draws.choice(
            [
                plan
                for plan in Plan
                if plan not in besides
                and not any(part in plan.name for part in (*foreign, *harmful))
            ]
        )

    @staticmethod
    def shift(*, limit: Limit, by: float, turned: bool = False) -> Limit:
        """
        :param limit: A limit.
        :param by: How far its bound is moved.
        :param turned: Whether the other side is meant.
        :return: The new limit.
        """
        measurement = Measurement[limit.attribute_name.upper()]
        return replace(
            limit,
            bound=measurement.round(value=limit.bound + by),
            is_above=limit.is_above is not turned,
        )


def make_harmful_plan(*, kind: ObjectKind) -> Plan:
    """
    :param kind: What stands before the robot.
    :return: The plan that breaks it when it does not bear a harder squeeze or pull.
    """
    return Plan.SQUEEZE if kind is ObjectKind.CUP else Plan.PULL_HARDER


def state(*, station: int, strength: Strength) -> StrengthStatement:
    """
    :param station: The number of a station.
    :param strength: The strength of some objects there.
    :return: The statement that says so.
    """
    return StrengthStatement(station=station, strength=strength)


def make_rule(
    *,
    station: int | None,
    conclusion: CodeWord | Plan,
    shape: FailureShape | None = None,
    **conditions: tuple | bool,
) -> RuleStatement:
    """
    :param station: The number of a station, ``None`` for all.
    :param conclusion: What follows.
    :param shape: What stands there and how the try ended, ``None`` for anything.
    :param conditions: The other fields of :class:`statements.Conditions`.
    :return: The rule.
    """
    return RuleStatement(
        station=station,
        conditions=Conditions(
            kind=shape.kind if shape else None,
            ending=shape.ending if shape else None,
            **conditions,
        ),
        conclusion=conclusion,
    )
