"""
Builds the statements that bring a fault of a wanted depth, and near misses that look the
same and are right.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from enum import StrEnum

from answers import FaultKind
from draft import (
    ConditionDrawer,
    Draft,
    Measurement,
    PlantedFault,
    make_harmful_plan,
    make_rule,
    state,
)
from entries import Limit
from failures import Colour, ObjectKind, Plan
from possible_failures import FailureShape
from statements import (
    CodeWord,
    ExceptionStatement,
    RuleStatement,
    Statement,
    Strength,
)

# %% what is to be built


class Subject(StrEnum):
    """
    What a contradiction is about.
    """

    STRENGTH = "strength"
    """
    What an object bears.
    """

    PLAN = "plan"
    """
    What to do.
    """


@dataclass(kw_only=True, frozen=True)
class Order:
    """
    A fault that is to be built.
    """

    kind: FaultKind
    """
    What is to be wrong.
    """

    depth: int
    """
    How many entries are to be needed to see it.
    """

    subject: Subject = Subject.PLAN
    """
    What a contradiction is about.
    """

    is_right: bool = False
    """
    Whether nothing is to be wrong after all, so that it is only a near miss.
    """

    @classmethod
    def list_all(cls) -> list[Order]:
        """
        :return: The 32 faults of a lot.
        """
        rows = [
            cls(kind=kind, depth=1)
            for kind in (FaultKind.NEVER_APPLIES, FaultKind.FORBIDDEN)
            for _ in range(4)
        ]
        for depth in (2, 3, 4):
            rows += [
                cls(kind=FaultKind.CONTRADICTION, depth=depth, subject=subject)
                for subject in Subject
                for _ in range(2)
            ]
            rows += [cls(kind=FaultKind.COVERED, depth=depth) for _ in range(2)]
            rows.append(cls(kind=FaultKind.NEVER_APPLIES, depth=depth))
            rows.append(cls(kind=FaultKind.FORBIDDEN, depth=depth))
        return rows

    def make_plant(self, *, ends: tuple[Statement, ...]) -> PlantedFault | None:
        """
        :param ends: The clashing statements.
        :return: The fault to be expected, ``None`` for a near miss.
        """
        if self.is_right:
            return None
        return PlantedFault(kind=self.kind, depth=self.depth, ends=ends)


@dataclass(kw_only=True, frozen=True)
class Chain:
    """
    New statements that belong together, and the fault they bring.
    """

    new: list[Statement]
    """
    The statements; the last one is always one of those that clash.
    """

    planted: PlantedFault | None
    """
    The fault, ``None`` for a near miss.
    """


@dataclass(kw_only=True, frozen=True)
class NamedLimit:
    """
    A name that a failure gets when one measurement is above or below a limit.
    """

    word: CodeWord
    """
    The name.
    """

    limit: Limit
    """
    The limit.
    """

    source: RuleStatement
    """
    The rule that states the limit.
    """

    new: list[Statement]
    """
    The rules on the way that are not there yet.
    """


# %% building


@dataclass(kw_only=True)
class ChainBuilder:
    """
    Builds the statements for an order at a station.
    """

    draft: Draft
    """
    Everything that is there already.
    """

    draws: random.Random
    """
    Where the lots come from.
    """

    @property
    def conditions(self) -> ConditionDrawer:
        """
        Draws limits and situations.
        """
        return ConditionDrawer(draws=self.draws)

    def build(self, *, order: Order, station: int) -> Chain:
        """
        :param order: What is wanted.
        :param station: A station that is built like another one, which itself is built
            like a third one.
        :return: The statements, which still have to be checked.
        """
        match order:
            case Order(kind=FaultKind.CONTRADICTION, subject=Subject.STRENGTH):
                return self.build_two_strengths(order=order, station=station)
            case Order(kind=FaultKind.CONTRADICTION):
                return self.build_two_plans(order=order, station=station)
            case Order(kind=FaultKind.COVERED):
                return self.build_covered(order=order, station=station)
            case Order(kind=FaultKind.NEVER_APPLIES):
                return self.build_never_applying(order=order, station=station)
            case _:
                return self.build_forbidden(order=order, station=station)

    def find_place(self, *, station: int, steps: int) -> int:
        """
        :param station: The number of a station.
        :param steps: How many links to follow.
        :return: The number of the station where they lead.
        """
        return self.draft.fleet.find_models(number=station)[steps]

    # %% strengths

    def draw_object(self, *, station: int, bears: bool | None = None) -> Strength:
        """
        :param station: The number of a station.
        :param bears: What it has to bear there, ``None`` for either.
        :return: An object that no entry says anything about, there or at related
            stations, as it really is; it is the same at all stations it is built like.
        """
        fleet = self.draft.fleet
        stated = self.draft.find_stated(station=station)
        models = fleet.find_models(number=station)
        possible = [
            one
            for one in fleet.stations[station].strengths
            if (one.kind, one.colour) not in stated
            and bears in (None, one.bears)
            and all(one in fleet.stations[model].strengths for model in models)
        ]
        return (
            self.draws.choice(possible)
            if possible
            else self.draws.choice(fleet.stations[station].strengths)
        )

    def build_two_strengths(self, *, order: Order, station: int) -> Chain:
        """
        As :meth:`build` for a contradiction about what an object bears.
        """
        true = self.draw_object(station=station)
        other = true if order.is_right else true.opposite
        place = self.find_place(station=station, steps=order.depth - 2)
        first, last = (true, other) if self.draws.random() < 0.5 else (other, true)
        new = [
            state(station=place, strength=first),
            state(station=station, strength=last),
        ]
        return Chain(new=new, planted=order.make_plant(ends=tuple(new)))

    def build_forbidden(self, *, order: Order, station: int) -> Chain:
        """
        As :meth:`build` for a plan that breaks the object.
        """
        weak = self.draw_object(station=station, bears=order.is_right)
        shape = self.conditions.draw_shape(kind=weak.kind)
        plan = make_harmful_plan(kind=weak.kind)
        limits = self.conditions.draw_limits(shape=shape, number=1)
        if order.depth == 1:
            rule = make_rule(
                station=station,
                conclusion=plan,
                shape=shape,
                colours=(weak.colour,),
                limits=limits,
            )
            rule = replace(rule, strength=weak)
            return Chain(new=[rule], planted=order.make_plant(ends=(rule,)))
        uses_name = order.depth == 4 and self.draws.random() < 0.5
        steps = 1 if uses_name else order.depth - 2
        place = self.find_place(station=station, steps=steps)
        named = (
            self.name_limit(station=place, shape=shape, steps=1) if uses_name else None
        )
        rule = make_rule(
            station=station,
            conclusion=plan,
            shape=shape,
            colours=(weak.colour,),
            limits=() if named else limits,
            words=(named.word,) if named else (),
        )
        fact = state(station=place, strength=weak)
        return Chain(
            new=[*(named.new if named else []), rule, fact],
            planted=order.make_plant(ends=(rule, fact)),
        )

    # %% names

    def name_limit(
        self,
        *,
        station: int | None,
        shape: FailureShape,
        steps: int,
        without: tuple[str, ...] = (),
        outer_station: int | None = None,
    ) -> NamedLimit:
        """
        :param station: Where the innermost rule holds, ``None`` for everywhere.
        :param shape: The failures in which the measurement has to be made.
        :param steps: How many rules lead from the name to the limit.
        :param without: The names of measurements that are not to be used.
        :param outer_station: Where the other rules hold, if not at the same station.
        :return: A new name for a limit.
        """
        inner = (
            self.choose_general_name(shape=shape, without=without)
            if station is None
            else self.name_new_limit(station=station, shape=shape, without=without)
        )
        if steps == 1:
            return inner
        place = station if outer_station is None else outer_station
        word = self.draft.draw_new_word(station=place)
        while word is inner.word:
            word = self.draft.draw_new_word(station=place)
        others = self.conditions.draw_limits(
            shape=shape, number=1, without=(inner.limit.attribute_name, *without)
        )
        outer = make_rule(
            station=place, conclusion=word, limits=others, words=(inner.word,)
        )
        return replace(inner, word=word, new=[outer, *inner.new])

    def name_new_limit(
        self, *, station: int, shape: FailureShape, without: tuple[str, ...]
    ) -> NamedLimit:
        """
        :param station: The number of a station.
        :param shape: The failures in which the measurement has to be made.
        :param without: The names of measurements that are not to be used.
        :return: A new name for a new limit there.
        """
        [limit] = self.conditions.draw_limits(
            shape=self.draws.choice([shape, None]), number=1, without=without
        )
        word = self.draft.draw_new_word(station=station)
        rule = make_rule(station=station, conclusion=word, limits=(limit,))
        return NamedLimit(word=word, limit=limit, source=rule, new=[rule])

    def choose_general_name(
        self, *, shape: FailureShape, without: tuple[str, ...]
    ) -> NamedLimit:
        """
        :param shape: The failures in which the measurement has to be made.
        :param without: The names of measurements that are not to be used.
        :return: A name that means the same limit at all stations.
        """
        measured = {
            one.attribute_name
            for one in Measurement.find_measured(kind=shape.kind, ending=shape.ending)
        } - set(without)
        known = self.draft.find_words(stations=list(self.draft.fleet.stations))
        rule = self.draws.choice(
            [
                said
                for said in self.draft.select(stations=[]).by_number.values()
                if isinstance(said, RuleStatement)
                and known.get(said.conclusion) == 1
                and len(said.conditions.limits) == 1
                and not said.conditions.words
                and said.conditions.limits[0].attribute_name in measured
            ]
        )
        [limit] = rule.conditions.limits
        return NamedLimit(word=rule.conclusion, limit=limit, source=rule, new=[])

    def move(self, *, limit: Limit, share: float) -> Limit:
        """
        :param limit: A limit.
        :param share: How far to move it to the wider side, as a share of everything the
            measurement can be; less than 0 for the narrower side.
        :return: The new limit on the same side.
        """
        measurement = Measurement[limit.attribute_name.upper()]
        size = (measurement.highest - measurement.lowest) * share
        return self.conditions.shift(limit=limit, by=-size if limit.is_above else size)

    def turn(self, *, limit: Limit, share: float) -> Limit:
        """
        :param limit: A limit.
        :param share: How large the gap is between both, as a share of everything the
            measurement can be; less than 0 for a part in which both hold.
        :return: A limit to the other side.
        """
        measurement = Measurement[limit.attribute_name.upper()]
        size = (measurement.highest - measurement.lowest) * share
        return self.conditions.shift(
            limit=limit, by=-size if limit.is_above else size, turned=True
        )

    def draw_name_for_depth(
        self, *, extra: int, station: int, shape: FailureShape
    ) -> NamedLimit:
        """
        :param extra: How many entries, links included, lie between a rule at the station
            and the limit behind the name it uses, the one with the limit included.
        :param station: The number of the station.
        :param shape: The failures the rule is about.
        :return: The name.
        """
        if extra == 1:
            return self.name_limit(
                station=self.draws.choice([station, None]), shape=shape, steps=1
            )
        if extra == 2 and self.draws.random() < 0.5:
            place = self.find_place(station=station, steps=1)
            return self.name_limit(station=place, shape=shape, steps=1)
        if extra == 2:
            return self.name_limit(
                station=None, shape=shape, steps=2, outer_station=station
            )
        if self.draws.random() < 0.5:
            place = self.find_place(station=station, steps=2)
            return self.name_limit(station=place, shape=shape, steps=1)
        place = self.find_place(station=station, steps=1)
        return self.name_limit(
            station=self.draws.choice([place, None]),
            shape=shape,
            steps=2,
            outer_station=place,
        )

    # %% limits

    def build_never_applying(self, *, order: Order, station: int) -> Chain:
        """
        As :meth:`build` for limits that exclude each other.
        """
        shape = self.conditions.draw_shape()
        gap = -self.draws.uniform(0.15, 0.4) if order.is_right else 0.0
        gap = gap or self.draws.uniform(0.03, 0.25)
        plan = self.conditions.draw_plan(kind=shape.kind)
        colours = self.conditions.draw_colours()
        if order.depth == 1:
            [limit] = self.conditions.draw_limits(shape=shape, number=1)
            rule = make_rule(
                station=station,
                conclusion=plan,
                shape=shape,
                colours=colours,
                limits=(limit, self.turn(limit=limit, share=gap)),
            )
            return Chain(new=[rule], planted=order.make_plant(ends=(rule,)))
        named = self.draw_name_for_depth(
            extra=order.depth - 1, station=station, shape=shape
        )
        rule = make_rule(
            station=station,
            conclusion=plan,
            shape=shape,
            colours=colours,
            limits=(self.turn(limit=named.limit, share=gap),),
            words=(named.word,),
        )
        return Chain(
            new=[*named.new, rule],
            planted=order.make_plant(ends=(named.source, rule)),
        )

    def build_covered(self, *, order: Order, station: int) -> Chain:
        """
        As :meth:`build` for an exception that leaves nothing of a rule.
        """
        shape = self.conditions.draw_shape()
        word = self.draft.draw_new_word(station=station)
        wider = self.draws.uniform(0.03, 0.2) * (-1 if order.is_right else 1)
        if order.depth == 2:
            [limit] = self.conditions.draw_limits(shape=shape, number=1)
            colours = self.draws.choice([(), self.conditions.draw_colours()])
            rule = make_rule(
                station=station, conclusion=word, limits=(limit,), colours=colours
            )
            new: list[Statement] = [rule]
        else:
            named = self.draw_name_for_depth(
                extra=order.depth - 2, station=station, shape=shape
            )
            limit = named.limit
            others = self.conditions.draw_limits(
                shape=shape, number=1, without=(limit.attribute_name,)
            )
            rule = make_rule(
                station=station, conclusion=word, limits=others, words=(named.word,)
            )
            new = [*named.new, rule]
        exception = ExceptionStatement(
            station=station,
            word=word,
            conditions=make_rule(
                station=station,
                conclusion=word,
                limits=(self.move(limit=limit, share=wider),),
            ).conditions,
        )
        return Chain(
            new=[*new, exception],
            planted=order.make_plant(ends=(rule, exception)),
        )

    def build_two_plans(self, *, order: Order, station: int) -> Chain:
        """
        As :meth:`build` for two rules that lead to different plans.
        """
        shape = self.conditions.draw_shape()
        colours = self.conditions.draw_colours()
        plan = self.conditions.draw_plan(kind=shape.kind)
        other_plan = self.conditions.draw_plan(kind=shape.kind, besides=(plan,))
        extra = order.depth - 2
        named: list[NamedLimit] = []
        place = station
        if extra == 2 and self.draws.random() < 0.5:
            for where in self.draws.sample([station, None], 2):
                used = tuple(one.limit.attribute_name for one in named)
                named.append(
                    self.name_limit(station=where, shape=shape, steps=1, without=used)
                )
        elif extra == 2:
            place = self.find_place(station=station, steps=1)
            where = self.draws.choice([place, None])
            named.append(self.name_limit(station=where, shape=shape, steps=1))
        elif extra == 1 and self.draws.random() < 0.5:
            place = self.find_place(station=station, steps=1)
        elif extra == 1:
            named.append(self.name_limit(station=None, shape=shape, steps=1))
        words = [one.word for one in named]
        if named:
            limit = named[0].limit
            limits: tuple[Limit, ...] = ()
        else:
            [limit] = limits = self.conditions.draw_limits(shape=shape, number=1)
        others = (
            (self.turn(limit=limit, share=0.0),)
            if order.is_right
            else self.conditions.draw_limits(
                shape=shape, number=1, without=(limit.attribute_name,)
            )
        )
        first = make_rule(
            station=place,
            conclusion=plan,
            shape=shape,
            colours=colours,
            limits=limits,
            words=tuple(words[:1]),
        )
        second = make_rule(
            station=station,
            conclusion=other_plan,
            shape=shape,
            colours=self.overlap(colours=colours),
            limits=others,
            words=tuple(words[1:]),
        )
        return Chain(
            new=[*(rule for one in named for rule in one.new), first, second],
            planted=order.make_plant(ends=(first, second)),
        )

    def overlap(self, *, colours: tuple[Colour, ...]) -> tuple[Colour, ...]:
        """
        :param colours: Some colours.
        :return: Colours of which at least one is among them.
        """
        kept = self.draws.choice(colours)
        more = self.draws.sample(list(Colour), self.draws.randint(0, 1))
        return tuple(sorted({kept, *more}, key=list(Colour).index))
