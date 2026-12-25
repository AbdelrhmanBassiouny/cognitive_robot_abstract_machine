"""
Draws by lot knowledge that grows, with a fixed small number of faults in it.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field, replace
from functools import cached_property

from typing_extensions import Any, Self

from cases import Task
from entries import Demand, Limit, Situation
from exceptions import NothingLeftToDrawError
from failures import Colour, Failure, ObjectKind, Plan
from faults import Alarm, FaultFinder, FaultKind
from known_entries import EverydaySpeech, KnownEntry, Style
from possible_failures import FailureShape
from prepare import find_lot_path
from saved import SavedKnowledge

# %% what is drawn


@dataclass(kw_only=True, frozen=True)
class PlantedFault:
    """
    A fault that was put in by lot.
    """

    entry: str
    """
    The name of the faulty entry.
    """

    kind: FaultKind
    """
    What is wrong with it.
    """

    def is_meant_by(self, *, alarm: Alarm, truth: list[Alarm]) -> bool:
        """
        :param alarm: What somebody says is wrong.
        :param truth: Everything that is really wrong.
        :return: Whether the alarm points at this fault: at the entry, and at the right
            other one if the fault is between two. The kind may be called wrongly as
            long as it is about as many entries.
        """
        return any(
            self.entry in real.names
            and real.kind is self.kind
            and real.names == alarm.names
            and real.kind.needs_partner == alarm.kind.needs_partner
            for real in truth
        )

    def to_json(self) -> dict[str, Any]:
        """
        :return: The fault as plain values.
        """
        return {"entry": self.entry, "fault": self.kind.value}


@dataclass(kw_only=True, frozen=True)
class CaseQuestion:
    """
    A question about which entries apply.
    """

    number: int
    """
    Its place among the questions.
    """

    text: str
    """
    The question in words.
    """

    failure: Failure | None = None
    """
    The failure it is about, ``None`` when it is about any that fits a description.
    """

    described: Situation | None = None
    """
    The description, ``None`` when it is about one failure.
    """

    @property
    def shape(self) -> FailureShape:
        """
        What stands there and how the try ended.
        """
        subject = self.failure or self.described
        return FailureShape(kind=subject.kind, ending=subject.ending)

    def find_answer(self, *, finder: FaultFinder) -> list[str]:
        """
        :param finder: Knows the conditions of all entries.
        :return: The entries that apply, or can apply.
        """
        if self.failure is not None:
            return finder.find_applying(failure=self.failure)
        return finder.find_possible(described=self.described.condition)


@dataclass(kw_only=True)
class GrowingKnowledge:
    """
    The entries of one lot; each smaller size is a part of every larger one.
    """

    lot_number: int
    """
    Which lot it is.
    """

    demand: Demand
    """
    The written demand.
    """

    entries: list[KnownEntry]
    """
    All entries, those of the smallest size first.
    """

    faults: list[PlantedFault]
    """
    The planted faults, which are there at every size.
    """

    newcomers: list[KnownEntry]
    """
    Entries that come one at a time when the others are there already.
    """

    questions: list[CaseQuestion] = field(default_factory=list)
    """
    What somebody asks, the same at every size.
    """

    def take(self, *, size: int) -> list[KnownEntry]:
        """
        :param size: How many entries.
        :return: As many entries, by their numbers.
        """
        return sorted(self.entries[:size], key=lambda entry: entry.number)

    def make_finder(self, *, entries: list[KnownEntry]) -> FaultFinder:
        """
        :param entries: Some entries.
        :return: What finds the faults among them as they were drawn.
        """
        return FaultFinder(
            conditions={
                entry.name: {entry.plan: entry.situation.condition} for entry in entries
            },
            demand=self.demand,
        )

    def to_json(self) -> dict[str, Any]:
        """
        :return: The entries and the faults as plain values, for a person to read.
        """
        return {
            "lot_number": self.lot_number,
            "strong_cup_colours": [
                colour.name for colour in self.demand.strong_cup_colours
            ],
            "faults": [fault.to_json() for fault in self.faults],
            "questions": [question.text for question in self.questions],
            "newcomers": [entry.to_json() for entry in self.newcomers],
            "entries": [entry.to_json() for entry in self.entries],
        }


# %% the room for entries that do not disturb each other


@dataclass(kw_only=True)
class RoomDivider:
    """
    Divides all failures of one shape into situations that never meet.
    """

    shape: FailureShape
    """
    What stands there and how the try ended.
    """

    values: dict[str, list[float]]
    """
    What was really measured in such failures, sorted, for each measurement.
    """

    draws: random.Random
    """
    Where the lots come from.
    """

    most_limits: int = 4
    """
    How many limits a situation may have.
    """

    @property
    def smallest_step(self) -> float:
        """
        All bounds are multiples of it.
        """
        return 0.5

    def divide(self, *, number: int) -> list[Situation]:
        """
        :param number: How many situations.
        :return: Situations that never meet and together cover nearly everything; fewer
            when there is no room for as many.
        """
        open_rooms = [Situation(kind=self.shape.kind, ending=self.shape.ending)]
        finished = []
        while open_rooms and len(open_rooms) + len(finished) < number:
            widest = min(open_rooms, key=self.count_steps)
            open_rooms.remove(widest)
            parts = self.split(room=widest)
            if parts:
                open_rooms += parts
            else:
                finished.append(widest)
        return [*open_rooms, *finished]

    @staticmethod
    def count_steps(room: Situation) -> int:
        """
        :param room: A situation.
        :return: How narrow it is already.
        """
        steps_for_colours = {0: 0, 2: 1, 1: 2}[len(room.colours)]
        return steps_for_colours + len(room.limits)

    def split(self, *, room: Situation) -> list[Situation]:
        """
        :param room: A situation.
        :return: Two or more situations inside of it that never meet, none when there is
            no room for them.
        """
        if not room.colours:
            colours = self.draws.sample(list(Colour), len(Colour))
            return [
                replace(room, colours=tuple(sorted(some, key=list(Colour).index)))
                for some in (colours[:2], colours[2:4], colours[4:6], colours[6:])
            ]
        limit = self.draw_limit(room=room)
        if len(room.colours) > 1 and (limit is None or self.draws.random() < 0.5):
            return [replace(room, colours=(colour,)) for colour in room.colours]
        if limit is None:
            return []
        return [
            self.add_limit(room=room, limit=replace(limit, is_above=is_above))
            for is_above in (True, False)
        ]

    def draw_limit(self, *, room: Situation) -> Limit | None:
        """
        :param room: A situation.
        :return: A limit that leaves room on both of its sides, ``None`` when there is
            none.
        """
        possible = []
        for name, values in self.values.items():
            own = [limit for limit in room.limits if limit.attribute_name == name]
            if not own and len(room.limits) >= self.most_limits:
                continue
            lower = max([values[0], *(one.bound for one in own if one.is_above)])
            upper = min([values[-1], *(one.bound for one in own if not one.is_above)])
            step = self.smallest_step
            bound = float(round(self.draws.uniform(lower, upper) / step) * step)
            if max(lower, 0.0) + step <= bound <= upper - step:
                possible.append(Limit(attribute_name=name, is_above=True, bound=bound))
        return self.draws.choice(possible) if possible else None

    @staticmethod
    def add_limit(*, room: Situation, limit: Limit) -> Situation:
        """
        :param room: A situation.
        :param limit: A limit inside of it.
        :return: The situation with the limit in the place of a wider one.
        """
        others = [one for one in room.limits if not one.follows_from(other=limit)]
        limits = sorted([*others, limit], key=lambda one: one.attribute_name)
        return replace(room, limits=tuple(limits))


# %% drawing everything


@dataclass(kw_only=True, frozen=True)
class Advice:
    """
    A situation with a plan, before it is written down.
    """

    situation: Situation
    """
    When it applies.
    """

    plan: Plan
    """
    What it says to do then.
    """


@dataclass(kw_only=True)
class KnowledgeDrawer:
    """
    Draws the entries, the faults among them, the newcomers and the questions.
    """

    lot_number: int
    """
    Which lot it is.
    """

    smallest_size: int = 48
    """
    How many entries the smallest knowledge has.
    """

    largest_size: int = 600
    """
    How many entries the largest knowledge has.
    """

    faults_of_each_kind: int = 3
    """
    How many faults of each kind are planted.
    """

    @property
    def workshop(self) -> int:
        """
        The workshop whose demand and measurements are used.
        """
        workshops = (1, 3, 4)
        return workshops[self.lot_number % len(workshops)]

    @cached_property
    def draws(self) -> random.Random:
        """
        Where all lots come from.
        """
        return random.Random(f"growing knowledge, lot {self.lot_number}")

    @cached_property
    def speech(self) -> EverydaySpeech:
        """
        Finds everyday words.
        """
        return EverydaySpeech(draws=self.draws)

    @cached_property
    def failures(self) -> list[Failure]:
        """
        Every stored failure of the workshop.
        """
        saved = SavedKnowledge.load(workshop=self.workshop, after=300)
        return [stored.failure for stored in saved.stored]

    @cached_property
    def demand(self) -> Demand:
        """
        The written demand of the workshop.
        """
        path = find_lot_path(workshop=self.workshop, lot_number=1)
        colours = json.loads(path.read_text())["strong_cup_colours"]
        return Demand(strong_cup_colours=tuple(Colour[name] for name in colours))

    # %% good entries

    def divide_room(self) -> list[Situation]:
        """
        :return: More situations than are needed, for every kind of failure that was met;
            none of them meet.
        """
        shapes = [
            shape
            for shape in FailureShape.every_known()
            if any(self.has_shape(failure=one, shape=shape) for one in self.failures)
        ]
        number = self.largest_size // len(shapes) + 4
        return [
            room
            for shape in shapes
            for room in RoomDivider(
                shape=shape, values=self.find_values(shape=shape), draws=self.draws
            ).divide(number=number)
        ]

    @staticmethod
    def has_shape(*, failure: Failure, shape: FailureShape) -> bool:
        """
        :param failure: A failure.
        :param shape: A shape.
        :return: Whether the failure has the shape.
        """
        return failure.kind is shape.kind and failure.ending is shape.ending

    def find_values(self, *, shape: FailureShape) -> dict[str, list[float]]:
        """
        :param shape: What stands there and how the try ended.
        :return: What was measured before the same kind of object, sorted, for every
            measurement such a failure can have and that has everyday words.
        """
        found = {}
        for name in self.speech.wordings["limits"]:
            if name in shape.never_measured:
                continue
            values = sorted(
                vars(failure)[name]
                for failure in self.failures
                if failure.kind is shape.kind and vars(failure)[name] is not None
            )
            few = len(values) // 50
            found[name] = values[few : len(values) - few]
        return found

    def draw_plan(
        self, *, situation: Situation, other_than: Plan | None = None
    ) -> Plan:
        """
        :param situation: A situation.
        :param other_than: A plan that is not wanted.
        :return: A plan that makes sense there and that the demand allows.
        """
        possible = [
            plan
            for plan in self.find_plans(kind=situation.kind)
            if plan is not other_than
            and not any(
                self.demand.forbids(plan=plan, kind=situation.kind, colour=colour)
                for colour in situation.colours or tuple(Colour)
            )
        ]
        return self.draws.choice(possible)

    @staticmethod
    def find_plans(*, kind: ObjectKind) -> list[Plan]:
        """
        :param kind: What stands before the robot.
        :return: Every plan that makes sense there, but not to call a person.
        """
        available = Plan.available(task=Task(kind.value))
        return [plan for plan in available if plan is not Plan.CALL_A_PERSON]

    # %% faulty entries

    def spoil(
        self, *, kind: FaultKind, target: Advice, free: list[Situation]
    ) -> Advice:
        """
        :param kind: What is to be wrong.
        :param target: A good entry; the faulty one is made from it.
        :param free: Situations that no entry covers yet; one of them may be used up.
        :return: The faulty entry.
        """
        match kind:
            case FaultKind.NEVER_APPLIES:
                return replace(
                    target, situation=self.make_impossible(situation=target.situation)
                )
            case FaultKind.BREAKS_DEMAND:
                weak = next(
                    room
                    for room in free
                    if room.kind is ObjectKind.CUP
                    and not set(room.colours) <= set(self.demand.strong_cup_colours)
                )
                free.remove(weak)
                harder = [
                    plan
                    for plan in self.find_plans(kind=weak.kind)
                    if "SQUEEZE" in plan.name
                ]
                return Advice(situation=weak, plan=self.draws.choice(harder))
            case FaultKind.CONTRADICTS:
                situation = self.shift(situation=target.situation)
                plan = self.draw_plan(situation=situation, other_than=target.plan)
                return Advice(situation=situation, plan=plan)
            case FaultKind.REPEATS:
                return replace(
                    target, situation=self.narrow(situation=target.situation)
                )

    def make_impossible(self, *, situation: Situation) -> Situation:
        """
        :param situation: A situation.
        :return: The same with one more limit, so that no failure is ever in it.
        """
        shape = FailureShape(kind=situation.kind, ending=situation.ending)
        limits = situation.limits
        if limits and self.draws.random() < 0.5:
            limit = self.draws.choice(limits)
            step = self.draws.choice([0.5, 1.0, 2.0])
            bound = limit.bound - step if limit.is_above else limit.bound + step
            kept = tuple(
                one for one in limits if one.attribute_name != limit.attribute_name
            )
            opposite = Limit(
                attribute_name=limit.attribute_name,
                is_above=not limit.is_above,
                bound=bound,
            )
            return replace(situation, limits=(*kept, limit, opposite))
        never = [
            name
            for name in self.speech.wordings["limits"]
            if name in shape.never_measured
        ]
        extra = Limit(
            attribute_name=self.draws.choice(never),
            is_above=self.draws.choice([True, False]),
            bound=self.draws.choice([2.0, 3.0, 4.0, 5.0]),
        )
        return replace(situation, limits=(*limits, extra))

    def narrow(self, *, situation: Situation) -> Situation:
        """
        :param situation: A situation.
        :return: The same or a narrower one.
        """
        limits = tuple(
            replace(
                limit,
                bound=limit.bound
                + self.draws.choice([0.0, 0.5, 1.0]) * (1 if limit.is_above else -1),
            )
            for limit in situation.limits
        )
        return replace(situation, limits=limits)

    def shift(self, *, situation: Situation) -> Situation:
        """
        :param situation: A situation.
        :return: One beside it that covers a part of it and may reach beyond.
        """
        limits = []
        for limit in situation.limits:
            change = self.draws.choice([-1.0, -0.5, 0.0, 0.5, 1.0, None])
            if change is not None:
                limits.append(replace(limit, bound=limit.bound + change))
        shape = FailureShape(kind=situation.kind, ending=situation.ending)
        used = {limit.attribute_name for limit in limits}
        values = {
            name: some
            for name, some in self.find_values(shape=shape).items()
            if name not in used
        }
        extra = RoomDivider(shape=shape, values=values, draws=self.draws).draw_limit(
            room=replace(situation, limits=())
        )
        if extra is not None and len(limits) < 4:
            is_above = self.draws.choice([True, False])
            limits.append(replace(extra, is_above=is_above))
        limits.sort(key=lambda one: one.attribute_name)
        return replace(situation, limits=tuple(limits))

    # %% everything together

    def draw(self) -> GrowingKnowledge:
        """
        :return: The knowledge, in which exactly the planted faults can be found.
        :raises NothingLeftToDrawError: When nothing fits together.
        """
        for _ in range(100):
            knowledge = self.try_to_draw()
            if self.is_as_planted(knowledge=knowledge):
                return knowledge
        raise NothingLeftToDrawError(lot_number=self.lot_number)

    def try_to_draw(self) -> GrowingKnowledge:
        """
        :return: Knowledge that may still hold faults nobody planted.
        """
        rooms = self.divide_room()
        self.draws.shuffle(rooms)
        kinds = [kind for kind in FaultKind for _ in range(self.faults_of_each_kind)]
        number_of_good = self.largest_size - len(kinds)
        good = [
            Advice(situation=room, plan=self.draw_plan(situation=room))
            for room in rooms[:number_of_good]
        ]
        free = rooms[number_of_good:]
        numbers = self.draws.sample(range(1, self.largest_size + 1), self.largest_size)
        faulty = [
            self.spoil(kind=kind, target=good[place], free=free)
            for place, kind in enumerate(kinds)
        ]
        newcomers = [
            self.spoil(kind=FaultKind.CONTRADICTS, target=good[len(kinds)], free=free),
            self.spoil(kind=FaultKind.REPEATS, target=good[len(kinds) + 1], free=free),
            *(
                Advice(situation=room, plan=self.draw_plan(situation=room))
                for room in free[:2]
            ),
        ]
        smallest_good = self.smallest_size - len(kinds)
        ordered = [*faulty, *good[:smallest_good], *good[smallest_good:]]
        styles = [
            *self.draw_styles_of_faults(),
            *self.draw_styles(number=smallest_good),
            *self.draw_styles(number=number_of_good - smallest_good),
        ]
        entries = [
            self.write(number=number, advice=advice, style=style)
            for number, advice, style in zip(numbers, ordered, styles)
        ]
        new_styles = [Style.STRICT, Style.EVERYDAY, Style.STRICT, Style.EVERYDAY]
        if self.lot_number % 2:
            new_styles.reverse()
        return GrowingKnowledge(
            lot_number=self.lot_number,
            demand=self.demand,
            entries=entries,
            faults=[
                PlantedFault(entry=entry.name, kind=kind)
                for entry, kind in zip(entries, kinds)
            ],
            newcomers=[
                self.write(number=self.largest_size + place, advice=advice, style=style)
                for place, (advice, style) in enumerate(
                    zip(newcomers, new_styles), start=1
                )
            ],
            questions=self.draw_questions(smallest=ordered[: self.smallest_size]),
        )

    def write(self, *, number: int, advice: Advice, style: Style) -> KnownEntry:
        """
        :param number: The number of the entry.
        :param advice: What it says.
        :param style: How it is written.
        :return: The entry.
        """
        return KnownEntry.write(
            number=number,
            situation=advice.situation,
            plan=advice.plan,
            style=style,
            speech=self.speech,
        )

    def draw_styles(self, *, number: int) -> list[Style]:
        """
        :param number: How many entries.
        :return: As many styles, half of each.
        """
        styles = [list(Style)[place % 2] for place in range(number)]
        self.draws.shuffle(styles)
        return styles

    def draw_styles_of_faults(self) -> list[Style]:
        """
        :return: The style of every planted fault: half of all in each, and both among
            the faults of every kind.
        """
        first = list(Style) if self.lot_number % 2 else list(reversed(Style))
        return [
            first[place % 2]
            for place in range(len(FaultKind) * self.faults_of_each_kind)
        ]

    def draw_questions(self, *, smallest: list[Advice]) -> list[CaseQuestion]:
        """
        :param smallest: The entries that are there at every size.
        :return: Four questions about one failure each, three of them touched by such an
            entry, and four about failures that are only described.
        """
        touched = [
            failure
            for failure in self.failures
            if any(one.situation.holds_for(failure=failure) for one in smallest)
        ]
        others = [failure for failure in self.failures if failure not in touched]
        failures = [
            *self.draws.sample(touched, min(3, len(touched))),
            self.draws.choice(others),
        ]
        questions = [
            CaseQuestion(
                number=number,
                text=f"This failure was met: {json.dumps(failure.known)}. Which entries "
                "apply to it?",
                failure=failure,
            )
            for number, failure in enumerate(failures, start=1)
        ]
        for place, one in enumerate(self.draws.sample(smallest[-20:], 4)):
            described = replace(
                one.situation,
                limits=self.draws.sample(
                    one.situation.limits, min(1, len(one.situation.limits))
                ),
            )
            described = replace(described, limits=tuple(described.limits))
            words = (
                self.speech.say_situation(situation=described)
                if place % 2 and described.limits
                else f"{described.text}."
            )
            questions.append(
                CaseQuestion(
                    number=len(questions) + 1,
                    text=f"Of a failure only this is known: {words} Which entries can "
                    "apply to it, depending on what is not known?",
                    described=described,
                )
            )
        return questions

    def is_as_planted(self, *, knowledge: GrowingKnowledge) -> bool:
        """
        :param knowledge: What was drawn.
        :return: Whether every size holds each planted fault, and nothing but these.
        """
        for size in (self.largest_size, self.smallest_size):
            entries = knowledge.take(size=size)
            alarms = knowledge.make_finder(entries=entries).find_all()
            found = {
                PlantedFault(entry=name, kind=alarm.kind)
                for alarm in alarms
                for name in alarm.names
            }
            planted = set(knowledge.faults)
            is_nothing_else = all(
                any(
                    fault.entry in alarm.names and fault.kind is alarm.kind
                    for fault in planted
                )
                for alarm in alarms
            )
            kinds_of_newcomers = [
                {
                    alarm.kind
                    for alarm in knowledge.make_finder(
                        entries=[*entries, newcomer]
                    ).find_about(name=newcomer.name)
                }
                for newcomer in knowledge.newcomers
            ]
            expected = [{FaultKind.CONTRADICTS}, {FaultKind.REPEATS}, set(), set()]
            if not (
                planted <= found and is_nothing_else and kinds_of_newcomers == expected
            ):
                return False
        return True
