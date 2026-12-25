"""
Decides failures with the entries as they were written, by really running them.
"""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field, make_dataclass, replace
from functools import cache, cached_property, partial

from typing_extensions import Any

from answers import NoPlan
from areas import Members, Span
from chain_checker import ChainChecker, HeldSaying, StationKnowledge
from failures import Failure, Plan
from krrood.entity_query_language.factories import add, entity
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
)
from krrood.entity_query_language.rdr.rule_tree import (
    insert_alternative,
    insert_refinement,
)
from krrood.entity_query_language.rdr.single_class import EQLSingleClassRDR
from krrood.patterns.called_positionally import called_positionally
from named_conditions import Topic
from noise import find_noise
from statements import CodeWord
from written_entries import PythonForm, RuleKey, RulesForm, WrittenEntry

# %% what both forms have in common


@dataclass(kw_only=True)
class ChainedDecider(ABC):
    """
    Finds the plan for a failure, also when the measurements are a little wrong.
    """

    @property
    @abstractmethod
    def entries(self) -> dict[int, WrittenEntry]:
        """
        The entries, taken apart.
        """

    @abstractmethod
    def find_plans(self, *, station: int, failure: Failure) -> frozenset[Plan]:
        """
        :param station: Where it happened.
        :param failure: What was measured.
        :return: Every plan that the entries lead to for exactly these measurements.
        """

    @cached_property
    def checker(self) -> ChainChecker:
        """
        Knows what holds at each station.
        """
        return ChainChecker(entries=self.entries)

    def decide(self, *, station: int, failure: Failure) -> str:
        """
        :param station: Where it happened.
        :param failure: What was measured.
        :return: The plan, or why there is none.
        """
        answers = {
            self.find_plans(station=station, failure=one)
            for one in self.vary(station=station, failure=failure)
        }
        if len(answers) > 1:
            return NoPlan.NOT_CERTAIN
        [plans] = answers
        return " or ".join(sorted(plan.name for plan in plans)) or NoPlan.NOTHING

    def vary(self, *, station: int, failure: Failure) -> Iterator[Failure]:
        """
        :param station: Where it happened.
        :param failure: What was measured.
        :return: The failure with every combination of values within twice the noise that
            lies differently to a bound that matters.
        """
        choices: dict[str, list[float]] = {}
        for name, bounds in self.find_bounds(station=station, failure=failure).items():
            value = vars(failure)[name]
            if value is None:
                continue
            reach = 2 * find_noise(attribute_name=name)
            near = sorted(one for one in bounds if abs(one - value) < reach)
            if near:
                corners = [value - reach, *near, value + reach]
                between = [(a + b) / 2 for a, b in itertools.pairwise(corners)]
                choices[name] = [value, *near, *between]
        for chosen in itertools.product(*choices.values()):
            yield replace(failure, **dict(zip(choices, chosen)))

    def find_bounds(self, *, station: int, failure: Failure) -> dict[str, set[float]]:
        """
        :param station: Where it happened.
        :param failure: What was measured.
        :return: The bounds on every measurement in the ways to a plan that such an
            object and such an ending allow.
        """
        known = self.checker.knowledge[station]
        found: dict[str, set[float]] = {}
        for held in known.held.get(Topic.PLAN, []):
            for way in known.find_ways(held=held, is_free=False):
                ranges = way.area.ranges
                if not all(
                    vars(failure)[name] in one.members
                    for name, one in ranges.items()
                    if isinstance(one, Members)
                ):
                    continue
                for name, one in ranges.items():
                    if isinstance(one, Span):
                        found.setdefault(name, set()).update({one.low, one.high})
        return found


# %% plain Python


@dataclass(kw_only=True)
class PythonDecider(ChainedDecider):
    """
    Runs the functions, which call each other through the names.
    """

    text: str
    """
    What was written.
    """

    known: StationKnowledge | None = None
    """
    What holds at the station in question.
    """

    concluded: dict[str, bool | None] = field(default_factory=dict)
    """
    What was already concluded of the failure in question.
    """

    @cached_property
    def form(self) -> PythonForm:
        """
        The functions.
        """
        helpers = {
            name: partial(self.conclude, name)
            for name in (*CodeWord, Topic.BEARS_HARDER)
        }
        return PythonForm.from_text(text=self.text, helpers=helpers)

    @cached_property
    def entries(self) -> dict[int, WrittenEntry]:
        return self.form.read_all()

    def find_plans(self, *, station: int, failure: Failure) -> frozenset[Plan]:
        self.known = self.checker.knowledge[station]
        self.concluded = {}
        return frozenset(
            Plan[value]
            for held in self.known.held.get(Topic.PLAN, [])
            for value in self.run(number=held.number, subject=Topic.PLAN, on=failure)
        )

    def run(self, *, number: int, subject: str, on: Failure) -> list[Any]:
        """
        :param number: The number of an entry.
        :param subject: What is asked about.
        :param on: The failure.
        :return: What the entry concludes about it.
        """
        placed = self.form.source.names[f"entry_{number}"]
        return [value for name, value in placed.function(on) if name == subject]

    @called_positionally
    def conclude(self, name: str, failure: Failure) -> bool | None:
        """
        :param name: A name or the strength of objects.
        :param failure: The failure.
        :return: What the entries conclude about it, ``None`` when they do not.
        """
        if name not in self.concluded:
            # A name that needs itself is not concluded.
            self.concluded[name] = None
            self.concluded[name] = self.find_conclusion(name=name, on=failure)
        return self.concluded[name]

    def find_conclusion(self, *, name: str, on: Failure) -> bool | None:
        """
        :param name: A name or the strength of objects.
        :param on: The failure.
        :return: What the nearest station says about a strength; a name is taken back by
            any exception.
        """
        is_strength = name == Topic.BEARS_HARDER
        held = (
            self.known.held_strengths if is_strength else self.known.held.get(name, [])
        )
        values = [
            value
            for one in held
            for value in self.run(number=one.number, subject=name, on=on)
        ]
        if is_strength:
            return next(iter(values), None)
        return all(values) if values else None


# %% EQL rules


@cache
def make_named_failure() -> type[Failure]:
    """
    :return: A failure that also keeps what was concluded of it.
    """
    return make_dataclass(
        "NamedFailure",
        [
            (name, bool | None, field(default=None))
            for name in (*map(str, CodeWord), str(Topic.BEARS_HARDER))
        ],
        bases=(Failure,),
        kw_only=True,
        module=__name__,
    )


@dataclass(kw_only=True, frozen=True)
class WrittenRule:
    """
    A rule as it goes into the engine.
    """

    condition: str
    """
    When it applies, in the condition language.
    """

    value: bool | Plan
    """
    What it concludes.
    """

    exceptions: tuple[str, ...] = ()
    """
    When its conclusion is taken back.
    """


@dataclass(kw_only=True)
class ConclusionTree:
    """
    All rules of one station about one subject, in the rule engine.
    """

    subject: str
    """
    What the rules conclude about.
    """

    rules: list[WrittenRule]
    """
    The rules; the first that applies counts.
    """

    @cached_property
    def engine(self) -> EQLSingleClassRDR:
        """
        The rules in the engine.
        """
        engine = EQLSingleClassRDR(
            case_type=make_named_failure(), conclusion_attribute_name=str(self.subject)
        )
        parser = ConditionParser(
            case_variable=engine.case_variable,
            vocabulary=CaseVocabulary.from_case_type(
                case_type=make_named_failure(), withheld_attribute_names=[Topic.PLAN]
            ),
        )
        for rule in self.rules:
            condition = parser.parse(text=rule.condition)
            if engine.query is None:
                query = entity(engine.case_variable).where(condition)
                with query:
                    add(engine.conclusion_variable, rule.value)
                query.build()
                engine.query = query
                anchor = query._conditions_root_
            else:
                anchor = insert_alternative(
                    engine.query._conditions_root_,
                    condition,
                    engine.conclusion_variable,
                    rule.value,
                )
            for exception in rule.exceptions:
                insert_refinement(
                    anchor,
                    parser.parse(text=exception),
                    engine.conclusion_variable,
                    False,
                )
        return engine

    def ask(self, *, failure: Failure) -> bool | Plan | None:
        """
        :param failure: A failure with everything that was concluded before.
        :return: What the rules conclude, ``None`` for nothing.
        """
        found = self.engine.classify(failure)
        return None if found is ... else found


@dataclass(kw_only=True)
class RulesDecider(ChainedDecider):
    """
    Asks the rule engine about one conclusion after the other.
    """

    text: str
    """
    What was written.
    """

    trees: dict[int, list[ConclusionTree]] = field(default_factory=dict)
    """
    For each station what was asked so far.
    """

    @cached_property
    def form(self) -> RulesForm:
        """
        The rules.
        """
        return RulesForm.from_text(text=self.text)

    @cached_property
    def entries(self) -> dict[int, WrittenEntry]:
        return self.form.read_all()

    def find_plans(self, *, station: int, failure: Failure) -> frozenset[Plan]:
        if station not in self.trees:
            self.trees[station] = list(self.grow_trees(station=station))
        named = make_named_failure()(**vars(failure))
        plans = set()
        for tree in self.trees[station]:
            found = tree.ask(failure=named)
            if tree.subject != Topic.PLAN:
                named = replace(named, **{tree.subject: found})
            elif found is not None:
                plans.add(found)
        return frozenset(plans)

    def grow_trees(self, *, station: int) -> Iterator[ConclusionTree]:
        """
        :param station: A station.
        :return: One tree for each conclusion, those that others need first; one for each
            plan at the end.
        """
        known = self.checker.knowledge[station]
        yield from self.grow(subject=Topic.BEARS_HARDER, held=known.held_strengths)
        for name in self.sort_names(known=known):
            yield from self.grow(subject=name, held=known.held[name])
        plans: dict[Plan, list[HeldSaying]] = {}
        for held in known.held.get(Topic.PLAN, []):
            plans.setdefault(held.saying.value, []).append(held)
        for some in plans.values():
            yield from self.grow(subject=Topic.PLAN, held=some)

    def grow(self, *, subject: str, held: list[HeldSaying]) -> Iterator[ConclusionTree]:
        """
        :param subject: What the rules conclude about.
        :param held: The rules that hold at a station.
        :return: Their tree, nothing when there is no rule.
        """
        is_name = subject in {*CodeWord}
        exceptions = tuple(
            self.find_text(held=one) for one in held if is_name and not one.saying.value
        )
        rules = [
            WrittenRule(
                condition=self.find_text(held=one),
                value=one.saying.value,
                exceptions=exceptions,
            )
            for one in held
            if one.saying.value or not is_name
        ]
        if rules:
            yield ConclusionTree(subject=subject, rules=rules)

    def find_text(self, *, held: HeldSaying) -> str:
        """
        :param held: Something an entry concludes.
        :return: Its condition as it was written.
        """
        place = next(
            place
            for place, saying in enumerate(self.entries[held.number].sayings)
            if saying is held.saying
        )
        written = self.form.by_number[held.number][RuleKey.RULES][place]
        return written[RuleKey.WHEN]

    @staticmethod
    def sort_names(*, known: StationKnowledge) -> list[str]:
        """
        :param known: What holds at a station.
        :return: The names that are given there, each after all that it needs.
        """
        names = [name for name in known.held if name in {*CodeWord}]
        needed = {
            name: {
                need
                for one in known.held[name]
                for need in one.saying.condition.attribute_names
                if need in names
            }
            for name in names
        }
        found: list[str] = []
        while ready := [
            name for name in names if name not in found and needed[name] <= set(found)
        ]:
            found += ready
        return found
