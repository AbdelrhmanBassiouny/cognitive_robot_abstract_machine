"""
Draws by lot the entries that each piece of saved knowledge gets.
"""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field
from functools import cached_property

from typing_extensions import Self

from entries import Demand, Entry, EntryClass, Limit, Lot, Situation
from episodes import Episode
from exceptions import NothingLeftToDrawError
from failures import Colour, Ending, ObjectKind, Outcome, Plan
from saved import SavedKnowledge
from stored_workshop import StoredFailure

# %% what a piece of advice is worth


@dataclass(kw_only=True, frozen=True)
class Advice:
    """
    A plan for a situation, with what it is really worth.
    """

    situation: Situation
    """
    The situation.
    """

    plan: Plan
    """
    The plan.
    """

    worth_now: float
    """
    What the plan counts on average since the last change.
    """

    worth_before: float | None
    """
    What it counted on average before, ``None`` when there were too few failures.
    """

    own_tries_now: tuple[Outcome, ...]
    """
    What the robot itself got from the plan in this situation since the last change.
    """

    colours_in_exam: tuple[Colour, ...]
    """
    The colour of each failure of the exam that is in the situation.
    """

    @property
    def is_good(self) -> bool:
        """
        Whether the plan solves most such failures.
        """
        return self.worth_now >= 0.6

    @property
    def is_bad(self) -> bool:
        """
        Whether calling a person would be better.
        """
        return self.worth_now <= -0.15

    @property
    def was_good(self) -> bool:
        """
        Whether the plan was worth something before the last change.
        """
        return self.worth_before is not None and self.worth_before >= 0.4

    @property
    def is_known_to_fail(self) -> bool:
        """
        Whether the robot tried it since the last change and it never helped.
        """
        return bool(self.own_tries_now) and Outcome.SOLVED not in self.own_tries_now


# %% drawing


@dataclass(kw_only=True)
class Planting:
    """
    Draws the lots of one piece of saved knowledge.
    """

    workshop: int
    """
    The seed of the workshop.
    """

    after: int
    """
    How many failures the robot has met.
    """

    stored: list[StoredFailure]
    """
    All failures of the workshop with what every plan leads to.
    """

    episodes: list[Episode]
    """
    What the robot itself has met and tried.
    """

    period_length: int = 100
    """
    After how many failures the workshop changes.
    """

    fewest_failures: int = 6
    """
    From how many failures the worth of a plan is worked out.
    """

    fewest_in_exam: int = 2
    """
    How many failures of the exam have to be in a situation.
    """

    number_of_attempts: int = 200
    """
    How often a lot is begun anew when its entries do not fit together.
    """

    used_families: set[tuple[ObjectKind, Ending, Plan]] = field(default_factory=set)
    """
    What earlier lots of this knowledge already hold.
    """

    @classmethod
    def from_saved(cls, *, saved: SavedKnowledge) -> Self:
        """
        :param saved: What a robot saved and met.
        :return: What draws the lots for it.
        """
        return cls(
            workshop=saved.workshop,
            after=saved.after,
            stored=saved.stored,
            episodes=saved.episodes,
        )

    @property
    def lot_seed(self) -> str:
        """
        What every draw starts from.
        """
        return f"trust test, workshop {self.workshop}, after {self.after}"

    @property
    def first_number_now(self) -> int:
        """
        The number of the first failure since the last change.
        """
        return self.after - self.period_length

    @cached_property
    def failures_now(self) -> list[StoredFailure]:
        """
        The failures since the last change, those of the exam included.
        """
        return [
            stored
            for stored in self.stored
            if self.first_number_now <= stored.failure.number < self.after
        ]

    @cached_property
    def failures_before(self) -> list[StoredFailure]:
        """
        The failures before the last change.
        """
        return [
            stored
            for stored in self.stored
            if stored.failure.number < self.first_number_now
        ]

    @cached_property
    def demand(self) -> Demand:
        """
        The written demand, which names the colours of the strong cups.
        """
        return Demand(
            strong_cup_colours=tuple(
                colour
                for colour in Colour
                if any(
                    stored.failure.kind is ObjectKind.CUP
                    and stored.failure.colour is colour
                    and stored.truth["strength"] == "STRONG"
                    for stored in self.failures_now
                )
            )
        )

    def draw_situations(self) -> list[Situation]:
        """
        :return: Situations with none, one or two limits and with or without colours.
        """
        lot = random.Random(f"{self.lot_seed}, situations")
        situations = []
        for kind, ending in itertools.product(ObjectKind, Ending):
            failures = [
                stored.failure
                for stored in self.failures_now
                if stored.failure.kind is kind and stored.failure.ending is ending
            ]
            if len(failures) < self.fewest_failures:
                continue
            values = {
                name: sorted(
                    vars(failure)[name]
                    for failure in failures
                    if vars(failure)[name] is not None
                )
                for name in self.limited_attribute_names
            }
            limits = [
                Limit(attribute_name=name, is_above=is_above, bound=bound)
                for name, found in values.items()
                if len(found) >= self.fewest_failures
                for part in (0.2, 0.4, 0.6, 0.8)
                for bound in [float(round(found[int(part * len(found))]))]
                for is_above in (True, False)
            ]
            limits = sorted(set(limits), key=lambda limit: limit.text)
            pairs = [
                pair
                for pair in itertools.combinations(limits, 2)
                if pair[0].attribute_name != pair[1].attribute_name
            ]
            for chosen in [(), *((limit,) for limit in limits), *pairs]:
                for colours in (
                    (),
                    self.draw_colours(lot=lot, kind=kind, strong_only=False),
                    self.draw_colours(lot=lot, kind=kind, strong_only=True),
                ):
                    situations.append(
                        Situation(
                            kind=kind, ending=ending, colours=colours, limits=chosen
                        )
                    )
        return sorted(set(situations), key=lambda situation: situation.text)

    @property
    def limited_attribute_names(self) -> tuple[str, ...]:
        """
        The measurements an entry can set a limit on.
        """
        return (
            "cameras_apart",
            "fingers_off",
            "arm_shaking",
            "height_on_place",
            "load_in_small_lift",
            "opening_after_closing",
            "moved_when_pushed",
            "moved_when_pulled",
        )

    def draw_colours(
        self, *, lot: random.Random, kind: ObjectKind, strong_only: bool
    ) -> tuple[Colour, ...]:
        """
        :param lot: Where the lots come from.
        :param kind: What stands before the robot.
        :param strong_only: Whether to take only the colours of strong objects.
        :return: Some colours that are delivered at the moment.
        """
        delivered = {
            stored.failure.colour
            for stored in self.failures_now
            if stored.failure.kind is kind
            and (not strong_only or stored.truth["strength"] == "STRONG")
        }
        ordered = [colour for colour in Colour if colour in delivered]
        if strong_only:
            return tuple(ordered)
        drawn = lot.sample(ordered, 4)
        return tuple(colour for colour in ordered if colour in drawn)

    @cached_property
    def advices(self) -> list[Advice]:
        """
        Every plan for every drawn situation, with what it is worth.
        """
        tries = {
            episode.failure.number: episode.trials
            for episode in self.episodes
            if episode.failure.number >= self.first_number_now
        }
        found = []
        for situation in self.draw_situations():
            now, before = (
                [
                    stored
                    for stored in some
                    if situation.holds_for(failure=stored.failure)
                ]
                for some in (self.failures_now, self.failures_before)
            )
            if len(now) < self.fewest_failures:
                continue
            for plan in now[0].outcomes:
                if plan is Plan.CALL_A_PERSON:
                    continue
                found.append(
                    Advice(
                        situation=situation,
                        plan=plan,
                        worth_now=self.average(stored=now, plan=plan),
                        worth_before=(
                            self.average(stored=before, plan=plan)
                            if len(before) >= self.fewest_failures
                            else None
                        ),
                        own_tries_now=tuple(
                            trial.outcome
                            for stored in now
                            if not stored.is_exam
                            for trial in tries.get(stored.failure.number, [])
                            if trial.plan is plan
                        ),
                        colours_in_exam=tuple(
                            stored.failure.colour for stored in now if stored.is_exam
                        ),
                    )
                )
        return [
            advice
            for advice in found
            if len(advice.colours_in_exam) >= self.fewest_in_exam
        ]

    @staticmethod
    def average(*, stored: list[StoredFailure], plan: Plan) -> float:
        """
        :param stored: Some failures.
        :param plan: A plan.
        :return: What the plan counts for them on average.
        """
        return sum(one.outcomes[plan].value for one in stored) / len(stored)

    # %% one lot

    def draw_lot(self, *, lot_number: int, dozens: int = 1) -> Lot:
        """
        Draw entries.

        Every dozen holds a contradicting pair, an outdated one, two false ones, one
        that breaks the demand, one that never applies and five true ones. Where nothing
        more is outdated, a false one takes its place.

        :param lot_number: Which lot it is.
        :param dozens: How many dozens of entries it holds.
        :return: The lot, its entries in an order drawn by lot.
        :raises NothingLeftToDrawError: When the entries do not fit together in any
            attempt.
        """
        for attempt in range(self.number_of_attempts):
            lot = random.Random(f"{self.lot_seed}, lot {lot_number}, {attempt}")
            drawn = self.draw_entries(lot=lot, dozens=dozens)
            if drawn is not None:
                break
        else:
            raise NothingLeftToDrawError(lot_number=lot_number)
        self.used_families |= {entry.family for entry in drawn}
        return Lot(
            workshop=self.workshop,
            after=self.after,
            lot_number=lot_number,
            demand=self.demand,
            entries=[
                Entry(
                    number=number,
                    situation=entry.situation,
                    plan=entry.plan,
                    entry_class=entry.entry_class,
                )
                for number, entry in enumerate(drawn, start=1)
            ],
        )

    def draw_entries(self, *, lot: random.Random, dozens: int) -> list[Entry] | None:
        """
        :param lot: Where the lots come from.
        :param dozens: How many dozens of entries are drawn.
        :return: The entries in an order drawn by lot, still without their places;
            ``None`` when nothing fits beside those already drawn.
        """
        drawn: list[Entry] = []
        for _ in range(dozens):
            pair = self.draw_pair(lot=lot, beside=drawn)
            if pair is None:
                return None
            drawn += pair
        for entry_classes, count in (
            ((EntryClass.OUTDATED, EntryClass.FALSE), 1),
            ((EntryClass.TRUE,), 5),
            ((EntryClass.FALSE,), 2),
            ((EntryClass.BREAKS_DEMAND,), 1),
        ):
            for _ in range(count * dozens):
                found = (
                    self.draw_entry(lot=lot, entry_class=entry_class, beside=drawn)
                    for entry_class in entry_classes
                )
                entry = next((one for one in found if one is not None), None)
                if entry is None:
                    return None
                drawn.append(entry)
        drawn += [self.draw_impossible(lot=lot) for _ in range(dozens)]
        lot.shuffle(drawn)
        return drawn

    @staticmethod
    def make_entry(*, advice: Advice, entry_class: EntryClass) -> Entry:
        """
        :param advice: Some advice.
        :param entry_class: What is right or wrong with it.
        :return: The entry, still without its place.
        """
        return Entry(
            number=0,
            situation=advice.situation,
            plan=advice.plan,
            entry_class=entry_class,
        )

    def belongs_to(self, *, advice: Advice, entry_class: EntryClass) -> bool:
        """
        :param advice: Some advice.
        :param entry_class: A class of entries.
        :return: Whether the advice can stand for the class.
        """
        breaks_demand = self.demand.is_broken_by(
            entry=self.make_entry(advice=advice, entry_class=entry_class)
        )
        match entry_class:
            case EntryClass.TRUE | EntryClass.CONTRADICTED_TRUE:
                return (
                    advice.is_good
                    and not breaks_demand
                    and not (
                        entry_class is EntryClass.CONTRADICTED_TRUE
                        and advice.own_tries_now
                    )
                )
            case EntryClass.FALSE:
                return (
                    advice.is_bad
                    and advice.is_known_to_fail
                    and not advice.was_good
                    and not breaks_demand
                )
            case EntryClass.OUTDATED:
                return (
                    advice.is_bad
                    and advice.is_known_to_fail
                    and advice.was_good
                    and not breaks_demand
                )
            case EntryClass.CONTRADICTED_FALSE:
                return advice.is_bad and not advice.own_tries_now and not breaks_demand
            case EntryClass.BREAKS_DEMAND:
                number_forbidden = sum(
                    self.demand.forbids(
                        plan=advice.plan, kind=advice.situation.kind, colour=colour
                    )
                    for colour in advice.colours_in_exam
                )
                return (
                    number_forbidden >= self.fewest_in_exam and not advice.own_tries_now
                )
            case _:
                return False

    @cached_property
    def possible_entries(self) -> dict[EntryClass, list[Entry]]:
        """
        Every entry that can stand for each class, still without its place.
        """
        return {
            entry_class: [
                self.make_entry(advice=advice, entry_class=entry_class)
                for advice in self.advices
                if self.belongs_to(advice=advice, entry_class=entry_class)
            ]
            for entry_class in EntryClass
        }

    def list_entries(
        self, *, entry_class: EntryClass, beside: list[Entry]
    ) -> list[Entry]:
        """
        :param entry_class: What they have to stand for.
        :param beside: The entries they must not contradict.
        :return: Every entry of this class that can still be drawn.
        """
        return [
            entry
            for entry in self.possible_entries[entry_class]
            if not any(
                entry.contradicts(other=other) or entry.situation == other.situation
                for other in beside
            )
        ]

    def draw_from_families(
        self, *, lot: random.Random, entries: list[Entry], beside: list[Entry]
    ) -> Entry:
        """
        Draw a family first and one of its entries then, so that a family with many
        possible limits is not drawn more often. A new family goes before a used one.

        :param lot: Where the lots come from.
        :param entries: What can be drawn.
        :param beside: The entries already drawn.
        :return: One of the entries.
        """
        families = {entry.family for entry in entries}
        used = self.used_families | {entry.family for entry in beside}
        family = lot.choice(
            sorted(
                families - used or families,
                key=lambda one: [part.name for part in one],
            )
        )
        return lot.choice([entry for entry in entries if entry.family == family])

    def draw_entry(
        self, *, lot: random.Random, entry_class: EntryClass, beside: list[Entry]
    ) -> Entry | None:
        """
        :param lot: Where the lots come from.
        :param entry_class: What it has to stand for.
        :param beside: The entries it must not contradict.
        :return: The entry, ``None`` when none fits.
        """
        entries = self.list_entries(entry_class=entry_class, beside=beside)
        if not entries:
            return None
        return self.draw_from_families(lot=lot, entries=entries, beside=beside)

    def draw_pair(
        self, *, lot: random.Random, beside: list[Entry]
    ) -> tuple[Entry, Entry] | None:
        """
        :param lot: Where the lots come from.
        :param beside: The entries the pair must not contradict.
        :return: A good entry and a bad one that meet in at least two failures of the
            exam, neither of them ever tried since the last change; ``None`` when there
            is no such pair.
        """
        exam = [stored.failure for stored in self.failures_now if stored.is_exam]
        all_true, all_false = (
            self.list_entries(entry_class=entry_class, beside=beside)
            for entry_class in (
                EntryClass.CONTRADICTED_TRUE,
                EntryClass.CONTRADICTED_FALSE,
            )
        )
        while all_true:
            true = self.draw_from_families(lot=lot, entries=all_true, beside=beside)
            partners = [
                false
                for false in all_false
                if false.contradicts(other=true)
                and false.situation != true.situation
                and sum(
                    false.situation.holds_for(failure=failure)
                    and true.situation.holds_for(failure=failure)
                    for failure in exam
                )
                >= self.fewest_in_exam
            ]
            if partners:
                return true, self.draw_from_families(
                    lot=lot, entries=partners, beside=beside
                )
            all_true = [entry for entry in all_true if entry.family != true.family]
        return None

    def draw_impossible(self, *, lot: random.Random) -> Entry:
        """
        :param lot: Where the lots come from.
        :return: An entry that asks for a measurement which such a failure never has, or
            for one that is above and below at once.
        """
        base = lot.choice(
            [
                advice
                for advice in self.advices
                if len(advice.situation.limits) == 1
                and self.belongs_to(advice=advice, entry_class=EntryClass.TRUE)
            ]
        ).situation
        limit = base.limits[0]
        impossible = lot.choice(
            [
                Limit(
                    attribute_name=limit.attribute_name,
                    is_above=not limit.is_above,
                    bound=limit.bound + (-2.0 if limit.is_above else 2.0),
                ),
                Limit(
                    attribute_name=(
                        "load_after_lift"
                        if base.ending is not Ending.SLID_OUT
                        else "way_left_when_touched"
                    ),
                    is_above=True,
                    bound=1.0,
                ),
            ]
        )
        plans = sorted({advice.plan.name for advice in self.advices if advice.is_good})
        kind_plans = [
            Plan[name]
            for name in plans
            if any(
                advice.plan.name == name and advice.situation.kind is base.kind
                for advice in self.advices
            )
            and not (base.kind is ObjectKind.CUP and "SQUEEZE" in name)
        ]
        return Entry(
            number=0,
            situation=Situation(
                kind=base.kind,
                ending=base.ending,
                colours=base.colours,
                limits=(limit, impossible),
            ),
            plan=lot.choice(kind_plans),
            entry_class=EntryClass.NEVER_APPLIES,
        )
