"""
Compares the engine with plain Python over the rules a language model wrote in the trust
test and in the test with growing knowledge.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from typing_extensions import Any

from comparing import Comparison
from drawing import CaseQuestion, GrowingKnowledge, KnowledgeDrawer
from entries import Entry, Lot
from failures import Failure, Plan
from forms import Rule, RuleTree
from language_model import read_json_object
from plain_rules import PlainRule, PlainRules
from saved import SavedKnowledge


# %% one set of rules


def read_plainly(*, rule: Rule) -> PlainRule:
    """
    :param rule: A rule as it was written.
    :return: The same in plain Python; it concludes its plan and its name, since names
        can come twice.
    """
    return PlainRule.from_text(
        condition=rule.condition,
        conclusion=(rule.plan.name, rule.name),
        exceptions=[read_plainly(rule=one) for one in rule.exceptions],
    )


@dataclass(kw_only=True)
class WrittenRules:
    """
    Some written rules, read by the engine and in plain Python.
    """

    rules: list[Rule]
    """
    The rules in order.
    """

    plain: PlainRules = field(init=False)
    """
    The same in plain Python.
    """

    tree: RuleTree = field(init=False)
    """
    The same in the engine.
    """

    def __post_init__(self) -> None:
        """
        Build both readings of the rules.
        """
        self.plain = PlainRules(rules=[read_plainly(rule=one) for one in self.rules])
        self.tree = RuleTree(rules=self.rules)

    def ask_engine(self, *, failure: Failure) -> tuple[str, str] | None:
        """
        :param failure: A failure.
        :return: The plan and the rule that gives it, ``None`` when no rule applies.
        """
        advised = self.tree.ask(failure=failure)
        return None if advised is None else (advised.plan.name, advised.source)

    def ask_plainly(self, *, failure: Failure) -> tuple[str, str] | None:
        """
        :param failure: A failure.
        :return: As :meth:`ask_engine`, read in plain Python.
        """
        deciding = self.plain.find_counting(case=failure)
        return None if deciding is None else deciding.conclusion

    def compare(
        self, *, failures: Iterable[Failure], comparison: Comparison, name: str
    ) -> None:
        """
        :param failures: The failures to ask about.
        :param comparison: What gets the answers.
        :param name: What the rules are called.
        """
        for failure in failures:
            comparison.compare(
                engine=self.ask_engine(failure=failure),
                plain=self.ask_plainly(failure=failure),
                question=f"{name}, failure {failure.number}",
            )


# %% the trust test


@dataclass(kw_only=True)
class TrustRules:
    """
    The rules of one run of the trust test with everything that was decided with them.
    """

    folder: Path
    """
    The run.
    """

    saved_path: Path
    """
    The file with the saved knowledge as rules.
    """

    lot: Lot
    """
    The new entries.
    """

    knowledge: SavedKnowledge
    """
    The workshop with its failures.
    """

    failures: dict[int, Failure] = field(init=False)
    """
    Every failure of the workshop by its number.
    """

    lines: list[dict[str, Any]] = field(init=False)
    """
    Everything that was decided in the run.
    """

    entries: dict[str, WrittenRules] = field(init=False)
    """
    The rule of each new entry by its name.
    """

    saved: WrittenRules = field(init=False)
    """
    The saved knowledge.
    """

    def __post_init__(self) -> None:
        """
        Read the run, and the rules as they were written in it.
        """
        self.failures = {
            stored.failure.number: stored.failure for stored in self.knowledge.stored
        }
        text = (self.folder / "decisions.jsonl").read_text()
        self.lines = [json.loads(line) for line in text.splitlines()]
        [written] = [
            line["decision"]["rules"]
            for line in self.lines
            if line["about"] == "written"
        ]
        self.entries = {
            one["name"]: WrittenRules(rules=[Rule.from_json(data=one)])
            for one in written
        }
        saved = json.loads(self.saved_path.read_text())["reply"]["rules"]
        self.saved = WrittenRules(rules=[Rule.from_json(data=one) for one in saved])

    def compare_engine(self, *, alone: Comparison, whole: Comparison) -> None:
        """
        :param alone: Gets the answers of each new entry by itself.
        :param whole: Gets the answers of the saved rules.
        """
        name = self.folder.name
        for entry in self.entries.values():
            entry.compare(failures=self.failures.values(), comparison=alone, name=name)
        self.saved.compare(failures=self.failures.values(), comparison=whole, name=name)

    def find_struck(self, *, about: str) -> frozenset[str]:
        """
        :param about: What the entries were judged in.
        :return: The entries that were struck out there.
        """
        return frozenset(
            line["entry"]
            for line in self.lines
            if line["about"] == about and line["decision"] == "strike"
        )

    def decide_plainly(
        self, *, failure: Failure, struck: frozenset[str]
    ) -> tuple[str, str]:
        """
        :param failure: A failure.
        :param struck: The entries that are left out.
        :return: The plan and where it comes from, read in plain Python.
        """
        for entry in self.lot.entries:
            if entry.name in struck:
                continue
            found = self.entries[entry.name].ask_plainly(failure=failure)
            if found is not None:
                return found[0], entry.name
        return self.saved.ask_plainly(failure=failure) or (
            Plan.CALL_A_PERSON.name,
            "no rule applies",
        )

    def compare_run(self, *, decided: Comparison) -> None:
        """
        :param decided: Gets every plan that was chosen during the run, with the rule it
            came from.
        """
        struck = {
            "act": self.find_struck(about="audit"),
            "exam_after_check": self.find_struck(about="audit"),
            "exam_after_program_alone": self.find_struck(about="program_alone"),
            "exam_with_every_entry": frozenset(),
            "exam_without_entries": frozenset(self.entries),
        }
        for line in self.lines:
            if line["about"] in struck:
                decided.compare(
                    engine=(line["decision"], line["because"]),
                    plain=self.decide_plainly(
                        failure=self.failures[line["failure"]],
                        struck=struck[line["about"]],
                    ),
                    question=f"{self.folder.name}, {line['about']}, {line['failure']}",
                )

    def compare_faithful(self, *, faithful: Comparison) -> None:
        """
        :param faithful: Gets, for each new entry, the failures for which the rule was
            found to do something else than its words.
        """
        for line in self.lines:
            if line["about"] != "writing":
                continue
            [entry] = [one for one in self.lot.entries if one.name == line["entry"]]
            plain = [
                failure.number
                for failure in self.failures.values()
                if self.applies_plainly(entry=entry, failure=failure)
                != entry.situation.holds_for(failure=failure)
            ]
            faithful.compare(
                engine=line["different_failures"],
                plain=plain,
                question=f"{self.folder.name}, {entry.name}",
            )

    def applies_plainly(self, *, entry: Entry, failure: Failure) -> bool:
        """
        :param entry: A new entry.
        :param failure: A failure.
        :return: Whether its rule gives its plan, read in plain Python.
        """
        found = self.entries[entry.name].ask_plainly(failure=failure)
        return found is not None and found[0] == entry.plan.name


# %% growing knowledge


@dataclass(kw_only=True)
class GrowingRules:
    """
    The rules of one run with growing knowledge.
    """

    folder: Path
    """
    The run.
    """

    lot_number: int
    """
    Which lot it was.
    """

    rules: dict[str, WrittenRules] = field(init=False)
    """
    The rule of each entry by its name, as it was written last.
    """

    def __post_init__(self) -> None:
        """
        Read the rules from the stored replies of the run.
        """
        packed = (self.folder / "raw_answers.jsonl.gz").read_bytes()
        asked = [
            json.loads(line) for line in gzip.decompress(packed).decode().splitlines()
        ]
        self.rules = {
            one["name"]: WrittenRules(rules=[Rule.from_json(data=one)])
            for each in asked
            if each["about"] in ("prepare", "newcomer")
            for one in read_json_object(text=each["replies"][-1])["rules"]
        }

    @cached_property
    def knowledge(self) -> GrowingKnowledge:
        """
        The lot, drawn again as it was before.
        """
        return KnowledgeDrawer(lot_number=self.lot_number).draw()

    @cached_property
    def questions(self) -> list[CaseQuestion]:
        """
        The questions about a single failure.
        """
        return [one for one in self.knowledge.questions if one.failure is not None]

    def compare_engine(self, *, alone: Comparison, others: list[Failure]) -> None:
        """
        :param alone: Gets the answers of each entry by itself about every failure that
            was asked about and about some others.
        :param others: The others.
        """
        for rules in self.rules.values():
            rules.compare(
                failures=[*(one.failure for one in self.questions), *others],
                comparison=alone,
                name=self.folder.name,
            )

    def compare_run(self, *, decided: Comparison) -> None:
        """
        :param decided: Gets the entries that were named for each question.
        """
        text = (self.folder / "decisions.jsonl").read_text()
        answers = {
            line["because"]: line["decision"]
            for line in map(json.loads, text.splitlines())
            if line["about"] == "question"
        }
        newcomers = {one.name for one in self.knowledge.newcomers}
        for one in self.questions:
            decided.compare(
                engine=sorted(answers[one.text]),
                plain=sorted(
                    name
                    for name, rules in self.rules.items()
                    if name not in newcomers
                    and rules.ask_plainly(failure=one.failure) is not None
                ),
                question=f"{self.folder.name}, question {one.number}",
            )
