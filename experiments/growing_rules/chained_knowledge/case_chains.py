"""
Builds the entries that decide a simulated failure, with a wanted number of entries.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import StrEnum

from answers import NoPlan
from draft import ConditionDrawer, Draft, Measurement, ProtectedCase, make_rule, state
from entries import Limit
from failures import Failure, Plan
from noise import find_noise
from possible_failures import FailureShape
from station_runs import StationFailure
from statements import (
    CodeWord,
    ExceptionStatement,
    Statement,
    Strength,
)
from truth import Truth

# %% what is wanted


class CaseAnswer(StrEnum):
    """
    What the right answer for a failure is to look like.
    """

    PLAN = "plan"
    """
    A plan.
    """

    NOTHING = "nothing"
    """
    No plan, since an exception takes back a name.
    """

    NOT_CERTAIN = "not certain"
    """
    A measurement lies too close to a limit.
    """


@dataclass(kw_only=True, frozen=True)
class CaseOrder:
    """
    A failure that is wanted.
    """

    depth: int
    """
    How many entries are to be needed for the answer.
    """

    answer: CaseAnswer
    """
    What the answer is to look like.
    """

    @classmethod
    def list_all(cls) -> list[CaseOrder]:
        """
        :return: The 48 orders of a lot, twelve for each depth.
        """
        rows = []
        for depth in (1, 2, 3, 4):
            nothing = 4 if depth > 2 else 0
            numbers = {
                CaseAnswer.NOT_CERTAIN: 4,
                CaseAnswer.NOTHING: nothing,
                CaseAnswer.PLAN: 8 - nothing,
            }
            rows += [
                cls(depth=depth, answer=answer)
                for answer, number in numbers.items()
                for _ in range(number)
            ]
        return rows


# %% limits around what was measured


@dataclass(kw_only=True)
class MeasuredLimits:
    """
    Draws limits that a failure keeps to; one of them can be a close one.
    """

    failure: Failure
    """
    The failure.
    """

    draws: random.Random
    """
    Where the lots come from.
    """

    is_close_wanted: bool
    """
    Whether one limit still has to lie within the noise.
    """

    used: set[str] = field(default_factory=set)
    """
    The names of the measurements that have a limit already.
    """

    def draw(self) -> Limit | None:
        """
        :return: A limit on a measurement that has none yet, ``None`` when none fits.
        """
        shape = FailureShape(kind=self.failure.kind, ending=self.failure.ending)
        possible = [
            limit
            for one in Measurement.find_measured(kind=shape.kind, ending=shape.ending)
            if one.attribute_name not in self.used
            and vars(self.failure)[one.attribute_name] is not None
            for is_above in (True, False)
            for limit in [self.draw_side(measurement=one, is_above=is_above)]
            if limit is not None
        ]
        if not possible:
            return None
        chosen = self.draws.choice(possible)
        self.used.add(chosen.attribute_name)
        self.is_close_wanted = False
        return chosen

    def draw_side(self, *, measurement: Measurement, is_above: bool) -> Limit | None:
        """
        :param measurement: A measurement.
        :param is_above: Whether a lower bound is wanted.
        :return: A bound on this side of the measured value, ``None`` when there is no
            room for one.
        """
        name = measurement.attribute_name
        value, noise = vars(self.failure)[name], find_noise(attribute_name=name)
        width = measurement.highest - measurement.lowest
        distance = (
            noise * self.draws.uniform(0.3, 1.5)
            if self.is_close_wanted
            else noise * 2.1 + width * self.draws.uniform(0.02, 0.3)
        )
        bound = measurement.round(
            value=value - distance if is_above else value + distance
        )
        gap = value - bound if is_above else bound - value
        is_right = 0 < gap < 1.8 * noise if self.is_close_wanted else gap > 2 * noise
        if not is_right:
            return None
        return Limit(attribute_name=name, is_above=is_above, bound=bound)


# %% building


@dataclass(kw_only=True)
class CaseBuilder:
    """
    Builds and adds the entries that decide one failure.
    """

    draft: Draft
    """
    Everything that is there already.
    """

    draws: random.Random
    """
    Where the lots come from.
    """

    def add_case(self, *, order: CaseOrder, found: StationFailure) -> bool:
        """
        :param order: What is wanted.
        :param found: A simulated failure.
        :return: Whether entries could be added that make it so.
        """
        new = self.build(order=order, found=found)
        if new is None:
            return False
        numbers = self.draft.add_if_right(new=new)
        if numbers is None:
            return False
        family = self.draft.find_family(station=found.station)
        truth = Truth(said=self.draft.select(stations=family))
        decision = truth.decide(station=found.station, failure=found.failure)
        wanted = {
            CaseAnswer.PLAN: decision.answer in Plan.__members__,
            CaseAnswer.NOTHING: decision.answer == NoPlan.NOTHING,
            CaseAnswer.NOT_CERTAIN: decision.answer == NoPlan.NOT_CERTAIN,
        }
        if not wanted[order.answer] or len(decision.entries) != order.depth:
            self.draft.remove(numbers=numbers)
            return False
        self.draft.cases.append(
            ProtectedCase(
                station=found.station, failure=found.failure, decision=decision
            )
        )
        return True

    def build(
        self, *, order: CaseOrder, found: StationFailure
    ) -> list[Statement] | None:
        """
        :param order: What is wanted.
        :param found: A simulated failure.
        :return: Entries that could do it, ``None`` when no limits fit.
        """
        station = found.station
        limits = MeasuredLimits(
            failure=found.failure,
            draws=self.draws,
            is_close_wanted=order.answer is CaseAnswer.NOT_CERTAIN,
        )
        stations = self.draft.fleet.find_models(number=station)
        names = {
            1: [()],
            2: [(0,), ()],
            3: [(0,), (1,), ()] if order.answer is not CaseAnswer.NOTHING else [(0,)],
            4: [(0,), (0, 0), (0, 1)],
        }[order.depth]
        if order.answer is CaseAnswer.NOTHING:
            names = [(0,)]
        chosen = self.draws.choice(names)
        exceptions = int(order.answer is CaseAnswer.NOTHING)
        steps = order.depth - 1 - len(chosen) - sum(chosen) - exceptions
        if steps < 0 or steps + sum(chosen) >= len(stations):
            return None
        place = stations[steps]
        if order.depth == 2 and not chosen and self.draws.random() < 0.6:
            return self.build_with_strength(found=found, limits=limits)
        words: tuple[CodeWord, ...] = ()
        rules: list[Statement] = []
        taken: list[CodeWord] = []
        for further in reversed(chosen):
            where = stations[steps + further]
            limit = limits.draw()
            word = self.draft.draw_new_word(station=where)
            if limit is None or word in taken:
                return None
            taken.append(word)
            rules.append(
                make_rule(station=where, conclusion=word, limits=(limit,), words=words)
            )
            words = (word,)
        own = () if chosen and self.draws.random() < 0.6 else (limits.draw(),)
        if None in own:
            return None
        rules.append(
            make_rule(
                station=place,
                conclusion=self.choose_plan(found=found),
                shape=FailureShape(
                    kind=found.failure.kind, ending=found.failure.ending
                ),
                colours=(found.failure.colour,),
                limits=own,
                words=words,
            )
        )
        if exceptions:
            limit = limits.draw()
            if limit is None:
                return None
            rules.append(
                ExceptionStatement(
                    station=place,
                    word=words[0],
                    conditions=make_rule(
                        station=place, conclusion=words[0], limits=(limit,)
                    ).conditions,
                )
            )
        return rules

    def build_with_strength(
        self, *, found: StationFailure, limits: MeasuredLimits
    ) -> list[Statement] | None:
        """
        :param found: A simulated failure.
        :param limits: Draws limits it keeps to.
        :return: A rule that asks what the object bears, and the fact that says it;
            ``None`` when the fact is there already or no limit fits.
        """
        failure = found.failure
        stated = self.draft.find_stated(station=found.station)
        limit = limits.draw()
        if (failure.kind, failure.colour) in stated or limit is None:
            return None
        bears = self.draft.fleet.stations[found.station].bears(
            kind=failure.kind, colour=failure.colour
        )
        strength = Strength(kind=failure.kind, colour=failure.colour, bears=bears)
        rule = make_rule(
            station=found.station,
            conclusion=self.choose_plan(found=found),
            shape=FailureShape(kind=failure.kind, ending=failure.ending),
            limits=(limit,),
            bears=bears,
        )
        return [state(station=found.station, strength=strength), rule]

    def choose_plan(self, *, found: StationFailure) -> Plan:
        """
        :param found: A simulated failure.
        :return: The plan with the fewest changes that works there and is not forbidden;
            a person is called when none works.
        """
        failure = found.failure
        bears = self.draft.fleet.stations[found.station].bears(
            kind=failure.kind, colour=failure.colour
        )
        possible = [
            plan
            for plan in found.solving_plans
            if bears or not Strength.is_tested_by(plan=plan, kind=failure.kind)
        ]
        return min(
            possible,
            key=lambda plan: "_AND_" in plan.name,
            default=Plan.CALL_A_PERSON,
        )
