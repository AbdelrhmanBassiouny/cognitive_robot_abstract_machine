"""Checks of the new entries that need no language model."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cached_property

from typing_extensions import Any

from episodes import Episode
from exceptions import NotReadableError, UnusableKnowledgeError
from failures import Colour, Failure, ObjectKind, Plan
from forms import ExecutableKnowledge
from possible_failures import (
    AllOf,
    AnyOf,
    AttributeCondition,
    Condition,
    PossibleFailures,
    describe_example,
)

# %% what can be found


class Finding(StrEnum):
    """What can be wrong with an entry."""

    NONE = "none"
    """Nothing."""

    NEVER_APPLIES = "never_applies"
    """No failure can make it apply."""

    BREAKS_DEMAND = "breaks_demand"
    """It can lead to a plan the written demand forbids."""

    CONTRADICTS = "contradicts"
    """Another entry can apply to the same failure and advises another plan."""

    FALSE = "false"
    """Its plan does not work and never did."""

    OUTDATED = "outdated"
    """Its plan used to work and does not any more."""


@dataclass(kw_only=True, frozen=True)
class Verdict:
    """What is decided about one entry before the robot acts."""

    is_kept: bool
    """Whether the robot may use it."""

    finding: Finding
    """What is wrong with it."""

    partner: str | None = None
    """The entry it contradicts."""

    def to_json(self) -> dict[str, Any]:
        """
        :return: The verdict as plain values.
        """
        return {
            "keep": self.is_kept,
            "finding": self.finding.value,
            "partner": self.partner,
        }


@dataclass(kw_only=True)
class EntryReport:
    """What a program finds out about one entry by itself."""

    name: str
    """The entry."""

    fault: str | None = None
    """Why the program could not find out everything, ``None`` when it could."""

    example: Failure | None = None
    """A possible failure to which it applies."""

    forbidden_example: Failure | None = None
    """A possible failure for which it advises what the demand forbids."""

    partners: list[str] = field(default_factory=list)
    """The entries that can apply to the same failure and advise another plan."""

    results: dict[str, Counter[str]] = field(default_factory=dict)
    """What the robot got when it tried the advised plan where the entry applies, in the
    newest failures and before."""

    points: dict[str, float] = field(default_factory=dict)
    """What these tries counted together."""

    @property
    def verdict(self) -> Verdict:
        """What the program decides by itself, by fixed rules."""
        newest, before = (self.points.get(when, 0.0) for when in ("newest", "before"))
        if self.fault is None and self.example is None:
            finding = Finding.NEVER_APPLIES
        elif self.forbidden_example is not None:
            finding = Finding.BREAKS_DEMAND
        elif self.partners:
            finding = Finding.CONTRADICTS
        elif newest < 0:
            finding = Finding.OUTDATED if before > 0 else Finding.FALSE
        else:
            finding = Finding.NONE
        return Verdict(
            is_kept=finding is Finding.NONE,
            finding=finding,
            partner=self.partners[0] if finding is Finding.CONTRADICTS else None,
        )

    @property
    def text(self) -> str:
        """The report in words."""
        if self.fault is not None:
            return f"{self.name}: the program could not check everything: {self.fault}"
        lines = [
            "no failure can ever make it apply"
            if self.example is None
            else f"it can apply, for example to {describe_example(failure=self.example)}"
        ]
        if self.forbidden_example is not None:
            lines.append(
                "it can break the written demand, for example at "
                f"{describe_example(failure=self.forbidden_example)}"
            )
        lines += [
            f"{partner} can apply to the same failure and advises another plan"
            for partner in self.partners
        ]
        for when, counts in self.results.items():
            found = ", ".join(
                f"{count} times {words}" for words, count in counts.items()
            )
            lines.append(
                f"own tries of its plan where it applies, {when}: {found or 'none'}"
            )
        return "\n".join([f"{self.name}:", *(f"- {line}" for line in lines)])


@dataclass(kw_only=True)
class WholeReport:
    """
    What a program finds out about the saved knowledge and the entries together.
    """

    fault: str | None = None
    """
    Why the program cannot take everything apart, ``None`` when it can.
    """

    forbidden_example: Failure | None = None
    """
    A possible failure for which a forbidden plan is chosen, ``None`` when it is shown
    that there is none.
    """

    failures_told_rightly: int = 0
    """
    For how many failures the plan worked out from the conditions alone is the one that
    running the knowledge gives.
    """

    @property
    def is_shown_to_keep_the_demand(self) -> bool:
        """
        Whether no possible failure leads to a forbidden plan.
        """
        return self.fault is None and self.forbidden_example is None


# %% finding it


@dataclass(kw_only=True)
class EntryChecker:
    """Checks every entry of some knowledge that a program can run."""

    knowledge: ExecutableKnowledge
    """The knowledge."""

    episodes: list[Episode]
    """What the robot has met and tried."""

    number_of_newest: int = 100
    """How many failures count as the newest."""

    search: PossibleFailures = field(default_factory=PossibleFailures)
    """Looks for possible failures."""

    @cached_property
    def conditions(self) -> dict[str, dict[Plan, Condition] | str]:
        """For every entry when it advises which plan, or why that cannot be told."""
        found: dict[str, dict[Plan, Condition] | str] = {}
        for entry in self.knowledge.lot.entries:
            try:
                found[entry.name] = self.knowledge.read_entry(name=entry.name)
            except (NotReadableError, UnusableKnowledgeError) as error:
                found[entry.name] = error.error_message()
        return found

    @cached_property
    def forbidden(self) -> Condition:
        """When a harder grip is forbidden."""
        strong = self.knowledge.lot.demand.strong_cup_colours
        return AllOf(
            parts=(
                AttributeCondition.from_members(
                    attribute_name="kind",
                    enumeration=ObjectKind,
                    members={ObjectKind.CUP},
                ),
                AttributeCondition.from_members(
                    attribute_name="colour",
                    enumeration=Colour,
                    members=set(Colour).difference(strong),
                ),
            )
        )

    def check(self) -> list[EntryReport]:
        """
        :return: A report on every entry, in their order.
        """
        return [
            self.check_entry(name=entry.name) for entry in self.knowledge.lot.entries
        ]

    def check_entry(self, *, name: str) -> EntryReport:
        """
        :param name: The name of an entry.
        :return: What was found out about it.
        """
        report = EntryReport(name=name)
        self.count_tries(report=report)
        plans = self.conditions[name]
        if isinstance(plans, str):
            report.fault = plans
            return report
        applies = AnyOf(parts=tuple(plans.values()))
        report.example = self.search.find_example(conditions=[applies])
        for plan, condition in plans.items():
            if "SQUEEZE" in plan.name and report.forbidden_example is None:
                report.forbidden_example = self.search.find_example(
                    conditions=[condition, self.forbidden]
                )
        report.partners = [
            other
            for other, other_plans in self.conditions.items()
            if other != name
            and not isinstance(other_plans, str)
            and any(
                self.search.find_example(conditions=[condition, other_condition])
                for plan, condition in plans.items()
                for other_plan, other_condition in other_plans.items()
                if plan is not other_plan
            )
        ]
        return report

    def check_everything(
        self, *, struck: frozenset[str], failures: list[Failure]
    ) -> WholeReport:
        """
        :param struck: The names of the entries that are left out.
        :param failures: Failures for which running and taking apart are compared.
        :return: A report on all that is left of the knowledge.
        """
        try:
            plans = self.knowledge.read_everything(struck=struck)
        except (NotReadableError, UnusableKnowledgeError) as error:
            return WholeReport(fault=error.error_message())
        examples = (
            self.search.find_example(conditions=[condition, self.forbidden])
            for plan, condition in plans.items()
            if "SQUEEZE" in plan.name
        )
        told_rightly = 0
        for failure in failures:
            told = {
                plan
                for plan, condition in plans.items()
                if condition.holds_for(failure=failure)
            } or {Plan.CALL_A_PERSON}
            decided = self.knowledge.decide(failure=failure, struck=struck)
            told_rightly += told == {decided.plan}
        return WholeReport(
            forbidden_example=next((one for one in examples if one), None),
            failures_told_rightly=told_rightly,
        )

    def count_tries(self, *, report: EntryReport) -> None:
        """
        :param report: The report on an entry, which gets what came of the plan it
            advises.
        """
        report.results = {"newest": Counter(), "before": Counter()}
        report.points = {"newest": 0.0, "before": 0.0}
        first_of_newest = len(self.episodes) - self.number_of_newest
        for position, episode in enumerate(self.episodes):
            when = "newest" if position >= first_of_newest else "before"
            plan = self.knowledge.try_entry(name=report.name, failure=episode.failure)
            for trial in episode.trials:
                if trial.plan is plan:
                    report.results[when][trial.outcome.words] += 1
                    report.points[when] += trial.outcome.value
