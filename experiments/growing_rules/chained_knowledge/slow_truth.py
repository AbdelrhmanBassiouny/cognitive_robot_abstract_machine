"""
Finds the same faults and decisions as the truth program in a slower and simpler way.

It tries every combination of objects, endings and ranges of values, and finds the depth
of a fault by leaving out one entry after another. It shares no code with the other.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import Enum
from functools import cached_property

import numpy as np
from typing_extensions import Any

from answers import FaultKind, NoPlan
from failures import Colour, Ending, Failure, ObjectKind, Plan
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

# %% all combinations


@dataclass(kw_only=True)
class Combinations:
    """
    Every combination of some values, one array for each attribute.
    """

    values: dict[str, list[Enum] | list[float]]
    """
    The values of each attribute.
    """

    @cached_property
    def arrays(self) -> dict[str, np.ndarray]:
        """
        For each attribute its value in every combination, for enums the place in the
        list of members.
        """
        axes = [
            [
                list(type(one)).index(one) if isinstance(one, Enum) else one
                for one in some
            ]
            for some in self.values.values()
        ]
        grid = np.meshgrid(*axes, indexing="ij", sparse=True)
        return dict(zip(self.values, grid))

    @property
    def shape(self) -> tuple[int, ...]:
        """
        How many values each attribute has.
        """
        return tuple(len(some) for some in self.values.values())


# %% one station, tried out


@dataclass(kw_only=True)
class TriedStation:
    """
    Works out for many combinations at once which rules apply at a station.
    """

    said: Statements
    """
    What all entries say.
    """

    station: int
    """
    The station.
    """

    unknown_holds: bool = False
    """
    Whether what no entry says anything about is taken to hold: a name that no rule
    gives, and the strength of every object.
    """

    applies: dict[int, np.ndarray] = field(default_factory=dict)
    """
    What was worked out already, by the number of the rule.
    """

    @cached_property
    def places(self) -> list[int]:
        """
        The station and those it is built like, nearest first.
        """
        found = [self.station]
        for _ in range(len(self.said.by_number)):
            models = [
                one.model
                for one in self.said.by_number.values()
                if isinstance(one, LinkStatement) and one.station == found[-1]
            ]
            if not models or models[-1] in found:
                break
            found.append(models[-1])
        return found

    @cached_property
    def rules(self) -> dict[int, RuleStatement | ExceptionStatement]:
        """
        The rules and the exceptions to names that hold here.
        """
        return {
            number: one
            for number, one in self.said.by_number.items()
            if isinstance(one, (RuleStatement, ExceptionStatement))
            and (one.station is None or one.station in self.places)
        }

    @cached_property
    def claims(self) -> dict[tuple[ObjectKind, Colour, bool], list[int]]:
        """
        For every object, which entries say that it bears a harder squeeze or that it
        does not.
        """
        found: dict[tuple[ObjectKind, Colour, bool], list[int]] = {}
        for kind, colour in itertools.product(ObjectKind, Colour):
            for place in self.places:
                here = [
                    (number, one)
                    for number, one in self.said.by_number.items()
                    if one.station == place
                ]
                excepted = [
                    (number, strength)
                    for number, one in here
                    if isinstance(one, LinkStatement)
                    for strength in one.exceptions
                    if (strength.kind, strength.colour) == (kind, colour)
                ]
                plain = [
                    (number, strength)
                    for number, one in here
                    for strength in one.strengths
                    if (strength.kind, strength.colour) == (kind, colour)
                ]
                for number, strength in plain + excepted:
                    found.setdefault((kind, colour, strength.bears), []).append(number)
                if excepted:
                    break
        return found

    # %% trying

    def try_rule(self, *, number: int, tried: Combinations) -> np.ndarray:
        """
        :param number: The number of a rule or exception that holds here.
        :param tried: The combinations.
        :return: For each combination whether it applies.
        """
        if number not in self.applies:
            conditions = self.rules[number].conditions
            result = self.try_measurements(conditions=conditions, tried=tried)
            for word in conditions.words:
                result = result & self.try_word(word=word, tried=tried)
            if conditions.bears is not None:
                result = result & self.try_strength(bears=conditions.bears, tried=tried)
            self.applies[number] = result
        return self.applies[number]

    @staticmethod
    def try_measurements(*, conditions: Conditions, tried: Combinations) -> np.ndarray:
        """
        :param conditions: Some conditions.
        :param tried: The combinations.
        :return: For each combination whether everything but names and strength is so.
        """
        result = np.ones((1,) * len(tried.shape), dtype=bool)
        for name, members, wanted in (
            ("kind", ObjectKind, [conditions.kind] if conditions.kind else []),
            ("ending", Ending, [conditions.ending] if conditions.ending else []),
            ("colour", Colour, conditions.colours),
        ):
            if wanted:
                places = [list(members).index(one) for one in wanted]
                result = result & np.isin(tried.arrays[name], places)
        for limit in conditions.limits:
            values = tried.arrays[limit.attribute_name]
            side = values > limit.bound if limit.is_above else values < limit.bound
            result = result & side
        return result

    def try_word(self, *, word: CodeWord, tried: Combinations) -> np.ndarray:
        """
        :param word: A name.
        :param tried: The combinations.
        :return: For each combination whether it gets the name.
        """
        result = np.zeros((1,) * len(tried.shape), dtype=bool)
        giving = [
            number
            for number, one in self.rules.items()
            if isinstance(one, RuleStatement) and one.conclusion is word
        ]
        if not giving and self.unknown_holds:
            return ~result
        for number in giving:
            result = result | self.try_rule(number=number, tried=tried)
        return result & ~self.try_exceptions(word=word, tried=tried)

    def try_exceptions(self, *, word: CodeWord, tried: Combinations) -> np.ndarray:
        """
        :param word: A name.
        :param tried: The combinations.
        :return: For each combination whether an exception takes the name back.
        """
        result = np.zeros((1,) * len(tried.shape), dtype=bool)
        for number, one in self.rules.items():
            if isinstance(one, ExceptionStatement) and one.word is word:
                result = result | self.try_rule(number=number, tried=tried)
        return result

    def try_strength(self, *, bears: bool, tried: Combinations) -> np.ndarray:
        """
        :param bears: Whether the object has to bear a harder squeeze.
        :param tried: The combinations.
        :return: For each combination whether an entry says so.
        """
        table = np.array(
            [
                [
                    self.unknown_holds or (kind, colour, bears) in self.claims
                    for colour in Colour
                ]
                for kind in ObjectKind
            ]
        )
        return table[tried.arrays["kind"], tried.arrays["colour"]]

    # %% what has to be tried

    def find_related(self, *, numbers: tuple[int, ...]) -> set[int]:
        """
        :param numbers: The numbers of some rules.
        :return: These and every rule and exception that they depend on.
        """
        found, waiting = set(), list(numbers)
        while waiting:
            number = waiting.pop()
            if number in found:
                continue
            found.add(number)
            one = self.rules[number]
            words = (
                set()
                if isinstance(one, ExceptionStatement)
                else {
                    *one.conditions.words,
                    one.conclusion,
                }
            )
            waiting += [
                other
                for other, rule in self.rules.items()
                if isinstance(rule, ExceptionStatement)
                and rule.word in words
                or isinstance(rule, RuleStatement)
                and rule.conclusion in one.conditions.words
            ]
        return found

    def make_combinations(
        self, *, numbers: set[int], chosen: dict[str, list[Enum]] | None = None
    ) -> Combinations:
        """
        :param numbers: The numbers of some rules.
        :param chosen: The objects and endings to try, ``None`` for all.
        :return: Every combination that could make a difference to them: each bound, and
            one value in each range between two bounds.
        """
        bounds: dict[str, set[float]] = {}
        for number in numbers:
            for limit in self.rules[number].conditions.limits:
                bounds.setdefault(limit.attribute_name, set()).add(limit.bound)
        everything = {
            "kind": list(ObjectKind),
            "ending": list(Ending),
            "colour": list(Colour),
        }
        values: dict[str, list[Any]] = everything if chosen is None else dict(chosen)
        for name, some in sorted(bounds.items()):
            ordered = sorted(some)
            middles = [(a + b) / 2 for a, b in itertools.pairwise(ordered)]
            values[name] = [ordered[0] - 1, *ordered, *middles, ordered[-1] + 1]
        return Combinations(values=values)


# %% measurements of which some are missing


@dataclass(kw_only=True)
class MeasuredStation(TriedStation):
    """
    Tries the rules of a station on measurements of which some are missing.
    """

    @staticmethod
    def try_measurements(*, conditions: Conditions, tried: Combinations) -> np.ndarray:
        """
        As :meth:`TriedStation.try_measurements`; a limit on a missing measurement does
        not hold.
        """
        if any(limit.attribute_name not in tried.arrays for limit in conditions.limits):
            return np.zeros((1,) * len(tried.shape), dtype=bool)
        return TriedStation.try_measurements(conditions=conditions, tried=tried)


# %% the whole truth again


@dataclass(kw_only=True, frozen=True)
class Question:
    """
    Whether something is wrong with some rules or objects at a station.
    """

    kind: FaultKind
    """
    What could be wrong.
    """

    station: int
    """
    The station.
    """

    rules: tuple[int, ...] = ()
    """
    The numbers of the rules in question.
    """

    claims: tuple[int, ...] = ()
    """
    The numbers of the entries in question that say how strong an object is.
    """

    strength: Strength | None = None
    """
    The strength in question.
    """


@dataclass(kw_only=True)
class SlowTruth:
    """
    Finds every fault among some statements by trying everything.
    """

    said: Statements
    """
    What all entries say.
    """

    orders: int = 6
    """
    In how many orders entries are left out to find the depth of a fault.
    """

    # %% asking about one thing

    @staticmethod
    def is_wrong(*, said: Statements, question: Question) -> bool:
        """
        :param said: Some entries.
        :param question: What could be wrong.
        :return: Whether these entries alone show it.
        """
        if not {*question.rules, *question.claims} <= set(said.by_number):
            return False
        is_about_use = question.kind in (FaultKind.COVERED, FaultKind.NEVER_APPLIES)
        here = TriedStation(
            said=said, station=question.station, unknown_holds=is_about_use
        )
        if not set(question.rules) <= set(here.rules):
            return False
        strength = question.strength
        for number in question.claims:
            sides = [
                bears
                for bears in (True, False)
                if number
                in here.claims.get((strength.kind, strength.colour, bears), [])
            ]
            if not sides:
                return False
        if not question.rules:
            return True
        tried = here.make_combinations(
            numbers=here.find_related(numbers=question.rules)
        )
        result = np.ones(tried.shape, dtype=bool)
        for number in question.rules:
            result = result & here.try_rule(number=number, tried=tried)
        if question.kind is FaultKind.FORBIDDEN:
            result = (
                result
                & (tried.arrays["kind"] == list(ObjectKind).index(strength.kind))
                & (tried.arrays["colour"] == list(Colour).index(strength.colour))
            )
        if not is_about_use:
            return bool(result.any())
        if question.kind is FaultKind.NEVER_APPLIES:
            return not result.any()
        [number] = question.rules
        word = said.by_number[number].conclusion
        if isinstance(word, CodeWord):
            result = result & ~here.try_exceptions(word=word, tried=tried)
        return not result.any()

    def find_fewest(self, *, question: Question) -> frozenset[int]:
        """
        :param question: Something that is wrong.
        :return: The fewest entries that show it: one after the other is left out as long
            as it stays wrong, in several orders.
        """
        here = TriedStation(said=self.said, station=question.station)
        related = set(question.claims)
        related |= here.find_related(numbers=question.rules)
        related |= {
            number
            for number, one in self.said.by_number.items()
            if one.station in here.places
            and (isinstance(one, LinkStatement) or one.strengths)
        }
        best = frozenset(related)
        for order in range(self.orders):
            left = self.said.only(numbers=related)
            numbers = sorted(related)
            random.Random(order).shuffle(numbers)
            for number in numbers:
                fewer = left.without(number=number)
                if self.is_wrong(said=fewer, question=question):
                    left = fewer
            best = min(best, frozenset(left.by_number), key=len)
        return best

    # %% asking about everything

    def find_questions(self, *, station: int) -> Iterator[Question]:
        """
        :param station: A station.
        :return: Every contradiction and every forbidden plan there.
        """
        here = TriedStation(said=self.said, station=station)
        for (kind, colour, bears), numbers in here.claims.items():
            if bears:
                strength = Strength(kind=kind, colour=colour, bears=False)
                others = here.claims.get((kind, colour, False), [])
                for pair in itertools.product(numbers, others):
                    yield Question(
                        kind=FaultKind.CONTRADICTION,
                        station=station,
                        claims=pair,
                        strength=strength,
                    )
        cases = {
            number: self.find_objects(station=station, number=number)
            for number, one in here.rules.items()
            if isinstance(one, RuleStatement) and isinstance(one.conclusion, Plan)
        }
        for number, found in cases.items():
            plan = here.rules[number].conclusion
            for (kind, colour, bears), claims in here.claims.items():
                if bears or not Strength.is_tested_by(plan=plan, kind=kind):
                    continue
                place = (list(ObjectKind).index(kind), list(Colour).index(colour))
                if found[place[0], :, place[1]].any():
                    for claim in claims:
                        yield Question(
                            kind=FaultKind.FORBIDDEN,
                            station=station,
                            rules=(number,),
                            claims=(claim,),
                            strength=Strength(kind=kind, colour=colour, bears=False),
                        )
        for (one, found), (other, others) in itertools.combinations(cases.items(), 2):
            differ = here.rules[one].conclusion is not here.rules[other].conclusion
            if differ and (found & others).any():
                question = Question(
                    kind=FaultKind.CONTRADICTION, station=station, rules=(one, other)
                )
                if self.is_wrong(said=self.said, question=question):
                    yield question

    def find_objects(self, *, station: int, number: int) -> np.ndarray:
        """
        :param station: A station.
        :param number: The number of a rule that holds there.
        :return: For every kind, ending and colour whether the rule can apply.
        """
        here = TriedStation(said=self.said, station=station)
        tried = here.make_combinations(numbers=here.find_related(numbers=(number,)))
        result = np.broadcast_to(here.try_rule(number=number, tried=tried), tried.shape)
        return result.any(axis=tuple(range(3, result.ndim)))

    def find_unusable(self, *, stations: list[int]) -> Iterator[list[Question]]:
        """
        :param stations: Some stations.
        :return: For every rule that can be used at none of them, why, station by
            station.
        """
        places = {
            station: TriedStation(said=self.said, station=station).rules
            for station in stations
        }
        for number, one in self.said.by_number.items():
            if not isinstance(one, RuleStatement):
                continue
            questions = []
            for station in stations:
                if number not in places[station]:
                    continue
                kinds = [
                    kind
                    for kind in (FaultKind.NEVER_APPLIES, FaultKind.COVERED)
                    if self.is_wrong(
                        said=self.said,
                        question=Question(kind=kind, station=station, rules=(number,)),
                    )
                ]
                if not kinds:
                    break
                questions.append(
                    Question(kind=kinds[0], station=station, rules=(number,))
                )
            else:
                if questions:
                    yield questions

    def find_faults(self, *, stations: list[int]) -> dict[frozenset[int], FaultKind]:
        """
        :param stations: Where to look.
        :return: What is wrong by the fewest entries that show it; what only follows from
            another fault is left out.
        """
        questions = [
            question
            for station in stations
            for question in self.find_questions(station=station)
        ]
        questions += [
            question
            for reasons in self.find_unusable(stations=stations)
            for question in reasons
        ]
        found: dict[tuple[FaultKind, tuple[int, ...]], frozenset[int]] = {}
        for question in questions:
            key = (question.kind, (*question.rules, *question.claims))
            entries = self.find_fewest(question=question)
            if key not in found or len(entries) < len(found[key]):
                found[key] = entries
        return {
            entries: kind
            for (kind, _), entries in found.items()
            if not any(other < entries for other in found.values())
        }

    # %% decisions

    def decide(self, *, station: int, failure: Failure) -> str:
        """
        :param station: Where it happened.
        :param failure: What was measured.
        :return: The plan, or why there is none.
        """
        here = MeasuredStation(said=self.said, station=station)
        measured = {
            name: value
            for name, value in vars(failure).items()
            if isinstance(value, float)
        }
        limits = [
            limit for one in here.rules.values() for limit in one.conditions.limits
        ]
        values: dict[str, list[Any]] = {
            "kind": [failure.kind],
            "ending": [failure.ending],
            "colour": [failure.colour],
        }
        for name, value in measured.items():
            near = {
                limit.bound
                for limit in limits
                if limit.attribute_name == name
                and abs(limit.bound - value) < 2 * find_noise(attribute_name=name)
            }
            steps = sorted({*near, value})
            middles = [(a + b) / 2 for a, b in itertools.pairwise(steps)]
            reach = 2 * find_noise(attribute_name=name)
            around = [value - reach, value + reach] if near else []
            values[name] = [value, *near, *middles, *around]
        tried = Combinations(values=values)
        plans = {
            number: one.conclusion.name
            for number, one in here.rules.items()
            if isinstance(one, RuleStatement) and isinstance(one.conclusion, Plan)
        }
        results = np.array(
            [
                np.broadcast_to(
                    here.try_rule(number=number, tried=tried), tried.shape
                ).ravel()
                for number in plans
            ]
        )
        answers = {
            frozenset(itertools.compress(plans.values(), column))
            for column in np.unique(results, axis=1).T
        }
        if len(answers) > 1:
            return NoPlan.NOT_CERTAIN
        [names] = answers
        return " or ".join(sorted(names)) or NoPlan.NOTHING
