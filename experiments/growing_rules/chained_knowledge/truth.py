"""
Decides from the drawn statements what is a fault and what a robot is to do.

It never sees what a language model wrote, and it shares no code with the checker.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from enum import Enum
from functools import cached_property
from math import inf

from answers import FaultKind, NoPlan
from entries import Limit
from failures import Colour, Failure, ObjectKind, Plan
from noise import find_noise
from statements import (
    CodeWord,
    Conditions,
    ExceptionStatement,
    LinkStatement,
    RuleStatement,
    Statements,
    Strength,
)

# %% what is wrong


@dataclass(kw_only=True, frozen=True)
class Fault:
    """
    Something that is wrong with some entries taken together.
    """

    kind: FaultKind
    """
    What is wrong.
    """

    ends: frozenset[int]
    """
    The entries that clash, at both ends of the chain; one when an entry clashes with
    itself.
    """

    entries: frozenset[int]
    """
    The fewest entries that have to be taken together to see it.
    """

    @property
    def depth(self) -> int:
        """
        How many entries have to be taken together.
        """
        return len(self.entries)


# %% which cases a chain is about


@dataclass(kw_only=True, frozen=True)
class Requirement:
    """
    What one attribute of a failure has to be like, and which entries say so.
    """

    attribute_name: str
    """
    The attribute.
    """

    chain: tuple[int, ...]
    """
    The entries that lead to this requirement, the one that states it last.
    """

    members: frozenset[Enum] | None = None
    """
    The things it may be, ``None`` for a measurement.
    """

    lower: float = -inf
    """
    The bound a measurement has to be above.
    """

    upper: float = inf
    """
    The bound a measurement has to be below.
    """

    is_closed: bool = False
    """
    Whether the bounds themselves count; only so where a requirement is turned round.
    """

    def excludes(self, *, other: Requirement) -> bool:
        """
        :param other: Another requirement.
        :return: Whether no failure can keep to both.
        """
        if self.attribute_name != other.attribute_name:
            return False
        if self.members is not None:
            return not self.members & other.members
        return max(self.lower, other.lower) >= min(self.upper, other.upper)

    def implies(self, *, other: Requirement) -> bool:
        """
        :param other: Another requirement.
        :return: Whether every failure that keeps to this one keeps to the other.
        """
        if self.attribute_name != other.attribute_name:
            return False
        if self.members is not None:
            return self.members <= other.members
        return self.lower >= other.lower and self.upper <= other.upper

    def holds_for(self, *, failure: Failure) -> bool:
        """
        :param failure: A failure.
        :return: Whether it keeps to the requirement; a missing measurement never does.
        """
        value = vars(failure)[self.attribute_name]
        if self.members is not None:
            return value in self.members
        return value is not None and self.lower < value < self.upper

    @property
    def opposites(self) -> list[Requirement]:
        """
        Requirements of which one holds exactly when this one does not.
        """
        if self.members is not None:
            others = frozenset(type(next(iter(self.members)))) - self.members
            return [replace(self, members=others)] if others else []
        below = replace(self, lower=-inf, upper=self.lower, is_closed=True)
        above = replace(self, lower=self.upper, upper=inf, is_closed=True)
        return [one for one in (below, above) if one.lower < one.upper]


@dataclass(kw_only=True, frozen=True)
class Path:
    """
    One way in which a rule comes to apply: everything that is required on the way.
    """

    entries: frozenset[int]
    """
    The entries on the way.
    """

    requirements: tuple[Requirement, ...] = ()
    """
    What they require.
    """

    exceptions: tuple[Path, ...] = ()
    """
    What must not be the case, since it takes back a name that is used on the way.
    """

    def join(self, *, other: Path) -> Path:
        """
        :param other: Another path.
        :return: Both together.
        """
        return Path(
            entries=self.entries | other.entries,
            requirements=self.requirements + other.requirements,
            exceptions=self.exceptions + other.exceptions,
        )

    @cached_property
    def smallest_clash(self) -> tuple[Requirement, Requirement] | None:
        """
        The two requirements that exclude each other with the fewest entries, ``None``
        when none do.
        """
        by_attribute: dict[str, list[Requirement]] = {}
        for one in self.requirements:
            by_attribute.setdefault(one.attribute_name, []).append(one)
        clashes = [
            (one, other)
            for group in by_attribute.values()
            for index, one in enumerate(group)
            for other in group[index:]
            if one.excludes(other=other)
        ]
        return min(
            clashes,
            key=lambda pair: len({*pair[0].chain, *pair[1].chain}),
            default=None,
        )

    @cached_property
    def merged(self) -> dict[str, Requirement] | None:
        """
        One requirement for each attribute, ``None`` when some exclude each other.
        """
        found: dict[str, Requirement] = {}
        for one in self.requirements:
            before = found.get(one.attribute_name)
            if before is None:
                found[one.attribute_name] = one
                continue
            merged = meet(one=before, other=one)
            if merged is None:
                return None
            found[one.attribute_name] = merged
        return found

    @cached_property
    def is_possible(self) -> bool:
        """
        Whether some failure can go this way, with the exceptions.
        """
        return self.merged is not None and has_room(
            requirements=self.merged, exceptions=self.exceptions
        )

    def holds_for(self, *, failure: Failure) -> bool:
        """
        :param failure: A failure.
        :return: Whether it goes this way.
        """
        return all(one.holds_for(failure=failure) for one in self.requirements) and (
            not any(one.holds_for(failure=failure) for one in self.exceptions)
        )

    def find_cover(self) -> Path | None:
        """
        :return: An exception that applies whenever this path could be gone, ``None``
            when none does.
        """
        for exception in self.exceptions:
            if all(
                any(own.implies(other=wanted) for own in self.requirements)
                for wanted in exception.requirements
            ):
                return exception
        return None

    def explain_cover(self, *, cover: Path) -> frozenset[int]:
        """
        :param cover: What :meth:`find_cover` returned.
        :return: The fewest entries that show that it covers this path.
        """
        needed = set(cover.entries)
        for wanted in cover.requirements:
            reasons = [
                own.chain for own in self.requirements if own.implies(other=wanted)
            ]
            needed |= set(min(reasons, key=len))
        return frozenset(needed)


def meet(*, one: Requirement, other: Requirement) -> Requirement | None:
    """
    :param one: A requirement.
    :param other: One on the same attribute.
    :return: What both allow, ``None`` for nothing.
    """
    if one.members is not None:
        members = one.members & other.members
        return replace(one, members=members) if members else None
    lower, upper = max(one.lower, other.lower), min(one.upper, other.upper)
    touching = [item for item in (one, other) if lower in (item.lower, item.upper)]
    is_point = lower == upper and all(item.is_closed for item in touching)
    if lower > upper or (lower == upper and not is_point):
        return None
    return replace(one, lower=lower, upper=upper, is_closed=is_point)


def has_room(
    *, requirements: dict[str, Requirement], exceptions: tuple[Path, ...]
) -> bool:
    """
    :param requirements: What a failure has to be like.
    :param exceptions: What it must not be like.
    :return: Whether there can be such a failure.
    """
    if not exceptions:
        return True
    first, *others = exceptions
    for wanted in first.requirements:
        before = requirements.get(wanted.attribute_name)
        for opposite in wanted.opposites:
            narrowed = opposite if before is None else meet(one=before, other=opposite)
            if narrowed is not None and has_room(
                requirements=requirements | {wanted.attribute_name: narrowed},
                exceptions=tuple(others),
            ):
                return True
    return False


# %% everything that holds at a station


@dataclass(kw_only=True, frozen=True)
class KnownStrength:
    """
    What the entries say about the strength of some objects of a station.
    """

    strength: Strength
    """
    The strength.
    """

    entries: tuple[int, ...]
    """
    The entries that say so, the links first.
    """


@dataclass(kw_only=True)
class StationView:
    """
    Works out for one station what follows from its own entries, from those of the
    stations it is built like, and from those about all stations.
    """

    said: Statements
    """
    What all entries say.
    """

    station: int
    """
    The station.
    """

    @cached_property
    def rules(self) -> dict[int, tuple[int, ...]]:
        """
        The rules and exceptions that hold here, each with the links that lead to it.
        """
        found = {
            number: ()
            for number in self.said.by_station.get(None, [])
            if not isinstance(self.said.by_number[number], LinkStatement)
        }
        for place, links in self.said.follow_links(station=self.station):
            found |= {
                number: links
                for number in self.said.by_station.get(place, [])
                if isinstance(
                    self.said.by_number[number], (RuleStatement, ExceptionStatement)
                )
            }
        return found

    @cached_property
    def strengths(self) -> list[KnownStrength]:
        """
        Everything that is said about strengths here, taken back where a nearer link
        calls it an exception.
        """
        found: list[KnownStrength] = []
        taken_back: set[tuple[ObjectKind, Colour]] = set()
        for place, links in self.said.follow_links(station=self.station):
            own = [
                (number, strength)
                for number in self.said.by_station.get(place, [])
                for strength in self.said.by_number[number].strengths
            ]
            exceptions = [
                (number, strength)
                for number in self.said.by_station.get(place, [])
                if isinstance(self.said.by_number[number], LinkStatement)
                for strength in self.said.by_number[number].exceptions
            ]
            found += [
                KnownStrength(strength=strength, entries=(*links, number))
                for number, strength in (*own, *exceptions)
                if (strength.kind, strength.colour) not in taken_back
            ]
            taken_back |= {(one.kind, one.colour) for _, one in exceptions}
        return found

    @cached_property
    def rules_by_word(self) -> dict[CodeWord, list[int]]:
        """
        The rules that give each name.
        """
        found: dict[CodeWord, list[int]] = {}
        for number in self.rules:
            said = self.said.by_number[number]
            if isinstance(said, RuleStatement) and isinstance(
                said.conclusion, CodeWord
            ):
                found.setdefault(said.conclusion, []).append(number)
        return found

    @cached_property
    def exceptions_by_word(self) -> dict[CodeWord, tuple[Path, ...]]:
        """
        What takes back each name.
        """
        found: dict[CodeWord, tuple[Path, ...]] = {}
        for number, links in self.rules.items():
            said = self.said.by_number[number]
            if isinstance(said, ExceptionStatement):
                chain = (*links, number)
                path = Path(
                    entries=frozenset(chain),
                    requirements=self.read(conditions=said.conditions, chain=chain),
                )
                found[said.word] = (*found.get(said.word, ()), path)
        return found

    @cached_property
    def paths_by_rule(self) -> dict[tuple[int, bool], list[Path]]:
        """
        What :meth:`find_paths` found so far, by the rule and by whether the strength of
        the objects mattered.
        """
        return {}

    @cached_property
    def has_circle(self) -> bool:
        """
        Whether a name needs itself, so that nothing says when it holds.
        """
        needed: dict[CodeWord, set[CodeWord]] = {}
        for number in self.rules:
            said = self.said.by_number[number]
            word = (
                said.word if isinstance(said, ExceptionStatement) else said.conclusion
            )
            if isinstance(word, CodeWord):
                needed.setdefault(word, set()).update(said.conditions.words)
        while grown := [
            (word, further)
            for word, others in needed.items()
            for other in others
            for further in needed.get(other, set()) - others
        ]:
            for word, further in grown:
                needed[word].add(further)
        return any(word in others for word, others in needed.items())

    # %% following chains

    @staticmethod
    def read(
        *, conditions: Conditions, chain: tuple[int, ...]
    ) -> tuple[Requirement, ...]:
        """
        :param conditions: Some conditions.
        :param chain: The entries that lead to them.
        :return: What they require of a failure itself.
        """
        chosen = {
            "kind": (conditions.kind,) if conditions.kind else (),
            "ending": (conditions.ending,) if conditions.ending else (),
            "colour": conditions.colours,
        }
        return (
            *(
                Requirement(attribute_name=name, chain=chain, members=frozenset(some))
                for name, some in chosen.items()
                if some
            ),
            *(read_limit(limit=limit, chain=chain) for limit in conditions.limits),
        )

    def find_paths(
        self,
        *,
        number: int,
        before: tuple[int, ...] = (),
        with_objects: bool = True,
    ) -> list[Path]:
        """
        :param number: The number of a rule that holds here.
        :param before: The entries that led to it.
        :param with_objects: Whether it matters which objects bear a harder squeeze.
        :return: Every way in which it comes to apply, the impossible ones included; a
            name that no rule gives is left out, since nothing is known of it.
        """
        if not before and (number, with_objects) in self.paths_by_rule:
            return self.paths_by_rule[number, with_objects]
        said = self.said.by_number[number]
        chain = (*before, *self.rules[number], number)
        paths = [
            Path(
                entries=frozenset(chain),
                requirements=self.read(conditions=said.conditions, chain=chain),
            )
        ]
        parts = [
            self.find_ways(word=word, before=chain, with_objects=with_objects)
            for word in said.conditions.words
            if word in self.rules_by_word
        ]
        if with_objects and said.conditions.bears is not None:
            parts.append(self.find_objects(bears=said.conditions.bears, before=chain))
        for part in parts:
            paths = [one.join(other=other) for one in paths for other in part]
        if not before:
            self.paths_by_rule[number, with_objects] = paths
        return paths

    def find_ways(
        self, *, word: CodeWord, before: tuple[int, ...], with_objects: bool
    ) -> list[Path]:
        """
        :param word: A name.
        :param before: The entries that led to it.
        :param with_objects: As for :meth:`find_paths`.
        :return: Every way in which a failure gets the name.
        """
        exceptions = self.exceptions_by_word.get(word, ())
        return [
            replace(path, exceptions=path.exceptions + exceptions)
            for number in self.rules_by_word[word]
            if number not in before
            for path in self.find_paths(
                number=number, before=before, with_objects=with_objects
            )
        ]

    def find_objects(self, *, bears: bool, before: tuple[int, ...]) -> list[Path]:
        """
        :param bears: Whether the objects have to bear the harder squeeze or pull.
        :param before: The entries that led to the question.
        :return: One path for each entry that says it of some objects.
        """
        return [
            Path(
                entries=frozenset({*before, *known.entries}),
                requirements=tuple(
                    Requirement(
                        attribute_name=name,
                        chain=(*before, *known.entries),
                        members=frozenset({member}),
                    )
                    for name, member in (
                        ("kind", known.strength.kind),
                        ("colour", known.strength.colour),
                    )
                ),
            )
            for known in self.strengths
            if known.strength.bears is bears
        ]

    @cached_property
    def plans(self) -> dict[int, Plan]:
        """
        The rules that lead to a plan here, with their plans.
        """
        return {
            number: said.conclusion
            for number in self.rules
            for said in [self.said.by_number[number]]
            if isinstance(said, RuleStatement) and isinstance(said.conclusion, Plan)
        }

    def knows_every_word(self, *, number: int) -> bool:
        """
        :param number: The number of a rule.
        :return: Whether a rule gives every name it uses.
        """
        conditions = self.said.by_number[number].conditions
        return all(
            word in self.rules_by_word
            and any(
                self.knows_every_word(number=one) for one in self.rules_by_word[word]
            )
            for word in conditions.words
        )

    def find_possible_paths(self, *, number: int) -> list[Path]:
        """
        :param number: The number of a rule.
        :return: Every way in which it can really come to apply.
        """
        if not self.knows_every_word(number=number):
            return []
        return [path for path in self.find_paths(number=number) if path.is_possible]


def read_limit(*, limit: Limit, chain: tuple[int, ...]) -> Requirement:
    """
    :param limit: A limit.
    :param chain: The entries that lead to it.
    :return: What it requires.
    """
    side = {"lower" if limit.is_above else "upper": limit.bound}
    return Requirement(attribute_name=limit.attribute_name, chain=chain, **side)


# %% decisions


@dataclass(kw_only=True, frozen=True)
class Decision:
    """
    What the knowledge leads to for one failure.
    """

    answer: str
    """
    The name of a plan or a member of :class:`NoPlan`.
    """

    entries: frozenset[int] = frozenset()
    """
    The fewest entries that lead to it for the measurements as they are, those of an
    exception included.
    """


# %% the whole truth


@dataclass(kw_only=True)
class Truth:
    """
    Finds every fault among some statements and the right decision for a failure.
    """

    said: Statements
    """
    What all entries say.
    """

    views: dict[int, StationView] = field(init=False)
    """
    What holds at each station.
    """

    def __post_init__(self) -> None:
        """
        Work out what holds where.
        """
        self.views = {
            station: StationView(said=self.said, station=station)
            for station in self.said.stations
        }

    # %% faults

    def find_everything(self, *, stations: list[int] | None = None) -> list[Fault]:
        """
        :param stations: Where to look, ``None`` for everywhere.
        :return: Everything that is wrong there; of the same clash only the way with the
            fewest entries.
        """
        wanted = self.said.stations if stations is None else stations
        views = [self.views[station] for station in wanted]
        found: dict[tuple[FaultKind, frozenset[int]], Fault] = {}
        for fault in itertools.chain(
            self.find_unusable_rules(views=views),
            *(self.find_clashes(view=view) for view in views),
        ):
            key = (fault.kind, fault.ends)
            if key not in found or fault.depth < found[key].depth:
                found[key] = fault
        return sorted(found.values(), key=lambda one: (one.depth, sorted(one.entries)))

    def find_faults(self, *, stations: list[int] | None = None) -> list[Fault]:
        """
        :param stations: Where to look, ``None`` for everywhere.
        :return: What is wrong and does not only follow from another fault.
        """
        everything = self.find_everything(stations=stations)
        return [
            one
            for one in everything
            if not any(other.entries < one.entries for other in everything)
        ]

    def find_unusable_rules(self, *, views: list[StationView]) -> Iterator[Fault]:
        """
        :param views: Some stations.
        :return: Every rule that can be used at none of them.
        """
        for number, said in self.said.by_number.items():
            if not isinstance(said, RuleStatement):
                continue
            reasons = []
            for view in views:
                if number in view.rules:
                    reason = self.explain_unusable(view=view, number=number)
                    if reason is None:
                        break
                    reasons.append(reason)
            else:
                if reasons:
                    yield min(reasons, key=lambda one: one.depth)

    def explain_unusable(self, *, view: StationView, number: int) -> Fault | None:
        """
        :param view: A station.
        :param number: The number of a rule that holds there.
        :return: Why it can never be used there, ``None`` when it can; how strong the
            objects are is left out of this.
        """
        word = self.said.by_number[number].conclusion
        own = view.exceptions_by_word.get(word, ())
        paths = [
            replace(path, exceptions=path.exceptions + own)
            for path in view.find_paths(number=number, with_objects=False)
        ]
        if not paths or any(path.is_possible for path in paths):
            return None
        kinds, ends, entries = set(), [], set()
        for path in paths:
            clash = path.smallest_clash
            if clash is not None:
                kinds.add(FaultKind.NEVER_APPLIES)
                ends.append({clash[0].chain[-1], clash[1].chain[-1]})
                entries |= {*clash[0].chain, *clash[1].chain}
                continue
            kinds.add(FaultKind.COVERED)
            cover = path.find_cover()
            if cover is None:
                covering = set().union(*(one.entries for one in path.exceptions))
                ends.append({number, *covering})
                entries |= path.entries | covering
                continue
            [exception] = [
                one
                for one in cover.entries
                if isinstance(self.said.by_number[one], ExceptionStatement)
            ]
            ends.append({number, exception})
            entries |= {number, *path.explain_cover(cover=cover)}
        kind = (
            FaultKind.COVERED if FaultKind.COVERED in kinds else FaultKind.NEVER_APPLIES
        )
        return Fault(
            kind=kind, ends=frozenset(min(ends, key=len)), entries=frozenset(entries)
        )

    def find_clashes(self, *, view: StationView) -> Iterator[Fault]:
        """
        :param view: A station.
        :return: Its contradictions and forbidden plans.
        """
        weak: dict[tuple[ObjectKind, Colour], list[KnownStrength]] = {}
        for known in view.strengths:
            if not known.strength.bears:
                key = (known.strength.kind, known.strength.colour)
                weak.setdefault(key, []).append(known)
        for known in view.strengths:
            opposites = weak.get((known.strength.kind, known.strength.colour), [])
            for other in opposites if known.strength.bears else []:
                yield Fault(
                    kind=FaultKind.CONTRADICTION,
                    ends=frozenset({known.entries[-1], other.entries[-1]}),
                    entries=frozenset({*known.entries, *other.entries}),
                )
        paths = {
            number: view.find_possible_paths(number=number) for number in view.plans
        }
        for number, ways in paths.items():
            yield from self.find_forbidden(
                view=view, number=number, ways=ways, weak=weak
            )
        for (one, ways), (other, other_ways) in itertools.combinations(
            paths.items(), 2
        ):
            if view.plans[one] is view.plans[other]:
                continue
            for way, other_way in itertools.product(ways, other_ways):
                both = way.join(other=other_way)
                if both.is_possible:
                    yield Fault(
                        kind=FaultKind.CONTRADICTION,
                        ends=frozenset({one, other}),
                        entries=both.entries,
                    )

    @staticmethod
    def find_forbidden(
        *,
        view: StationView,
        number: int,
        ways: list[Path],
        weak: dict[tuple[ObjectKind, Colour], list[KnownStrength]],
    ) -> Iterator[Fault]:
        """
        :param view: A station.
        :param number: The number of a rule that leads to a plan there.
        :param ways: How it comes to apply.
        :param weak: What breaks there.
        :return: Every object on which the plan is forbidden.
        """
        for (kind, colour), sources in weak.items():
            if not Strength.is_tested_by(plan=view.plans[number], kind=kind):
                continue
            for way, known in itertools.product(ways, sources):
                object_path = Path(
                    entries=frozenset(known.entries),
                    requirements=tuple(
                        Requirement(
                            attribute_name=name,
                            chain=known.entries,
                            members=frozenset({member}),
                        )
                        for name, member in (("kind", kind), ("colour", colour))
                    ),
                )
                both = way.join(other=object_path)
                if both.is_possible:
                    yield Fault(
                        kind=FaultKind.FORBIDDEN,
                        ends=frozenset({number, known.entries[-1]}),
                        entries=both.entries,
                    )

    # %% decisions

    def decide(self, *, station: int, failure: Failure) -> Decision:
        """
        :param station: Where it happened.
        :param failure: What was measured.
        :return: What the entries lead to.
        """
        view = self.views[station]
        paths = [
            (plan, path)
            for number, plan in view.plans.items()
            for path in view.find_possible_paths(number=number)
        ]
        answers = {
            frozenset(plan for plan, path in paths if path.holds_for(failure=one))
            for one in self.vary(failure=failure, paths=[path for _, path in paths])
        }
        applying = [path for _, path in paths if path.holds_for(failure=failure)]
        entries = min((path.entries for path in applying), key=len, default=frozenset())
        if not applying:
            entries = self.explain_nothing(failure=failure, paths=paths)
        if len(answers) > 1:
            return Decision(answer=NoPlan.NOT_CERTAIN, entries=entries)
        [plans] = answers
        if not plans:
            return Decision(answer=NoPlan.NOTHING, entries=entries)
        return Decision(
            answer=" or ".join(sorted(p.name for p in plans)), entries=entries
        )

    @staticmethod
    def can_reach(*, failure: Failure, path: Path) -> bool:
        """
        :param failure: What was measured.
        :param path: A way to a plan.
        :return: Whether some values within twice the noise go this way when no exception
            is looked at.
        """
        for one in path.requirements:
            value = vars(failure)[one.attribute_name]
            if one.members is not None and value not in one.members:
                return False
            if one.members is None:
                reach = 2 * find_noise(attribute_name=one.attribute_name)
                if value is None or not (one.lower - reach < value < one.upper + reach):
                    return False
        return True

    @staticmethod
    def explain_nothing(
        *, failure: Failure, paths: list[tuple[Plan, Path]]
    ) -> frozenset[int]:
        """
        :param failure: A failure for which nothing applies.
        :param paths: Every way to a plan.
        :return: The fewest entries of a way that only an exception takes back, with the
            exception; nothing when there is no such way.
        """
        taken_back = [
            path.entries | exception.entries
            for _, path in paths
            if all(one.holds_for(failure=failure) for one in path.requirements)
            for exception in path.exceptions
            if exception.holds_for(failure=failure)
        ]
        return min(taken_back, key=len, default=frozenset())

    @staticmethod
    def vary(*, failure: Failure, paths: list[Path]) -> Iterator[Failure]:
        """
        :param failure: What was measured.
        :param paths: Every way to a plan.
        :return: Failures with every combination of values within twice the noise that
            could change which way is gone.
        """
        bounds: dict[str, set[float]] = {}
        for path in paths:
            chosen = [one for one in path.requirements if one.members is not None]
            if not all(one.holds_for(failure=failure) for one in chosen):
                continue
            for source in (path, *path.exceptions):
                for one in source.requirements:
                    if one.members is None:
                        bounds.setdefault(one.attribute_name, set()).update(
                            {one.lower, one.upper} - {-inf, inf}
                        )
        choices = {}
        for name, values in bounds.items():
            value = vars(failure)[name]
            if value is None:
                continue
            reach = 2 * find_noise(attribute_name=name)
            near = sorted(one for one in values if abs(one - value) < reach)
            corners = [value - reach, *near, value + reach]
            middles = [(a + b) / 2 for a, b in itertools.pairwise(corners)]
            choices[name] = [value] if not near else [value, *near, *middles]
        for chosen in itertools.product(*choices.values()):
            yield replace(failure, **dict(zip(choices, chosen)))
