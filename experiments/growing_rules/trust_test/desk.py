"""
Answers the look-ups of a language model that judges or explains the knowledge.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from typing_extensions import Any

from check import EntryChecker
from earlier_failures import EarlierFailures
from episodes import Episode
from exceptions import NotReadableError, UnusableKnowledgeError
from failures import Failure, Plan
from forms import ExecutableKnowledge, Knowledge
from krrood.entity_query_language.factories import variable
from krrood.entity_query_language.rdr.condition_language import ConditionParser
from krrood.entity_query_language.rdr.exceptions import ConditionLanguageError
from possible_failures import (
    AnyOf,
    Condition,
    PossibleFailures,
    describe_example,
    read_vocabulary,
)
from reading import ConditionReader

# %% the look-ups


@dataclass(kw_only=True)
class Desk:
    """
    Answers look-ups about the failures so far, about what is possible and, where a
    program can run the knowledge, about the knowledge.
    """

    knowledge: Knowledge
    """
    The knowledge in one form.
    """

    episodes: list[Episode]
    """
    What the robot has met and tried.
    """

    new_failures: dict[str, Failure] = field(default_factory=dict)
    """
    Failures the questions are about, by their letter.
    """

    search: PossibleFailures = field(default_factory=PossibleFailures)
    """
    Looks for possible failures.
    """

    def answer(self, *, look_up: Any) -> str:
        """
        :param look_up: The look-up as a language model wrote it.
        :return: What was found, or why nothing could be looked up.
        """
        match look_up, self.knowledge:
            case {"look_up": "can_be_true", "condition": str(condition)}, _:
                return self.find_out_whether_possible(text=condition)
            case {"look_up": "run", "failure": str(letter)}, ExecutableKnowledge():
                return self.run(letter=letter)
            case (
                {"look_up": "entries_possible", "condition": str(condition)},
                ExecutableKnowledge(),
            ):
                return self.find_possible_entries(text=condition)
            case (
                {"look_up": "entries_reading", "attribute": str(name)},
                ExecutableKnowledge(),
            ):
                return self.find_reading_entries(attribute_name=name)
        if not isinstance(look_up, dict):
            return "A look-up is a JSON object."
        return EarlierFailures(episodes=self.episodes).answer(look_up=look_up)

    def read_condition(self, *, text: str) -> Condition | str:
        """
        :param text: A condition in the condition language.
        :return: The condition, or what is wrong with it.
        """
        parser = ConditionParser(
            case_variable=variable(Failure, domain=[]), vocabulary=read_vocabulary()
        )
        try:
            parser.parse(text=text)
            return ConditionReader(
                failure_name="case_variable", missing_differs=False
            ).read(node=ast.parse(text.strip(), mode="eval").body)
        except (ConditionLanguageError, NotReadableError) as error:
            return f"The condition was refused: {error}"

    def find_out_whether_possible(self, *, text: str) -> str:
        """
        :param text: A condition.
        :return: Whether any failure can make it true.
        """
        condition = self.read_condition(text=text)
        if isinstance(condition, str):
            return condition
        example = self.search.find_example(conditions=[condition])
        if example is None:
            return "No failure can make it true."
        return f"It can be true, for example for {describe_example(failure=example)}"

    def run(self, *, letter: str) -> str:
        """
        :param letter: The letter of a new failure.
        :return: Which entries apply to it and what the whole knowledge decides.
        """
        if letter not in self.new_failures:
            return f"There is no new failure {letter}."
        failure = self.new_failures[letter]
        applying = {
            entry.name: self.knowledge.try_entry(name=entry.name, failure=failure)
            for entry in self.knowledge.lot.entries
        }
        named = [f"{name} ({plan.name})" for name, plan in applying.items() if plan]
        try:
            decided = self.knowledge.decide(failure=failure, struck=frozenset())
        except UnusableKnowledgeError as error:
            return f"The knowledge breaks off: {error.fault}"
        return (
            f"Entries that apply: {', '.join(named) or 'none'}. "
            f"Decision: {decided.plan.name}, because of {decided.source}."
        )

    def find_possible_entries(self, *, text: str) -> str:
        """
        :param text: A condition.
        :return: Which entries can apply to a failure that makes it true.
        """
        condition = self.read_condition(text=text)
        if isinstance(condition, str):
            return condition
        found = []
        for name, plans in self.entry_conditions.items():
            if isinstance(plans, str):
                found.append(f"{name} (cannot be read: {plans})")
                continue
            possible = [
                plan.name
                for plan, applies in plans.items()
                if self.search.find_example(conditions=[condition, applies])
            ]
            found += [f"{name} ({plan})" for plan in possible]
        return f"Entries that can apply: {', '.join(found) or 'none'}."

    def find_reading_entries(self, *, attribute_name: str) -> str:
        """
        :param attribute_name: An attribute of a failure.
        :return: Which entries read it.
        """
        found = [
            name
            for name, plans in self.entry_conditions.items()
            if not isinstance(plans, str)
            and attribute_name in AnyOf(parts=tuple(plans.values())).attribute_names
        ]
        return f"Entries that read it: {', '.join(found) or 'none'}."

    @property
    def entry_conditions(self) -> dict[str, dict[Plan, Condition] | str]:
        """
        For every entry when it advises which plan, or why that cannot be told.
        """
        return EntryChecker(knowledge=self.knowledge, episodes=self.episodes).conditions
