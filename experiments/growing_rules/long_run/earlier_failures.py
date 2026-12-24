"""
Lets a language model look things up among all failures the robot has met.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from typing_extensions import Any

from episodes import Episode
from failures import Failure
from krrood.entity_query_language.factories import variable
from krrood.entity_query_language.rdr.condition_language import (
    CaseVocabulary,
    ConditionParser,
)
from krrood.entity_query_language.rdr.exceptions import ConditionLanguageError
from krrood.entity_query_language.rdr.guard_condition import GuardCondition

# %% looking up


@dataclass(kw_only=True)
class EarlierFailures:
    """
    Answers look-ups about failures that are over.
    """

    episodes: list[Episode]
    """
    The failures, oldest first.
    """

    number_named: int = 12
    """
    How many of the matching failures are named, the newest first.
    """

    def answer(self, *, look_up: dict[str, Any]) -> str:
        """
        :param look_up: The look-up as a language model wrote it.
        :return: What was found, or why nothing could be looked up.
        """
        match look_up:
            case {"look_up": "matching_failures", "condition": str(condition)}:
                return self.count_matching(condition=condition)
            case {"look_up": "failure", "number": int(number)}:
                for episode in self.episodes:
                    if episode.failure.number == number:
                        return episode.text
                return f"There is no earlier failure with the number {number}."
            case _:
                return "This look-up does not exist or lacks something."

    def count_matching(self, *, condition: str) -> str:
        """
        :param condition: A condition in the language of the rules.
        :return: What each plan led to where it is true, and the newest such failures; or
            what is wrong with the condition.
        """
        case_variable = variable(Failure, domain=[])
        parser = ConditionParser(
            case_variable=case_variable,
            vocabulary=CaseVocabulary.from_case_type(
                case_type=Failure, withheld_attribute_names=["plan"]
            ),
        )
        try:
            guard = GuardCondition(original_expression=parser.parse(text=condition))
        except ConditionLanguageError as error:
            return f"The condition was refused: {error}"
        matching = [
            episode
            for episode in self.episodes
            if guard.holds_for(shared_variable=case_variable, case=episode.failure)
        ]
        led_to: dict[str, Counter[str]] = {}
        for episode in matching:
            for trial in episode.trials:
                led_to.setdefault(trial.plan.name, Counter())[trial.outcome.words] += 1
        lines = [f"True for {len(matching)} of {len(self.episodes)} earlier failures."]
        lines += [
            f"- {plan}: "
            + ", ".join(f"{count} times {words}" for words, count in counts.items())
            for plan, counts in sorted(led_to.items())
        ]
        lines += [
            f"number {episode.failure.number}: {episode.tried}"
            for episode in reversed(matching[-self.number_named :])
        ]
        return "\n".join(lines)
