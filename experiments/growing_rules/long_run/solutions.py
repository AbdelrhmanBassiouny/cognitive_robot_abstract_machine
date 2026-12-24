"""The solutions of the long run: who decides, and what is remembered."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from typing_extensions import Any

from actions import Repair
from cases import Task
from failures import Ending, Failure, ObjectKind, Outcome, Plan
from krrood.entity_query_language.rdr.condition_language import CaseVocabulary
from language_model import LanguageModel, Usage, read_json_object

# %% what happened


@dataclass(kw_only=True)
class Trial:
    """One plan that was carried out."""

    plan: Plan
    """The plan."""

    outcome: Outcome
    """What came of it."""


@dataclass(kw_only=True)
class Episode:
    """A failure and everything the robot did about it."""

    failure: Failure
    """What the robot measured."""

    trials: list[Trial] = field(default_factory=list)
    """The plans in the order they were chosen."""

    number_of_tries: int = 3
    """How many plans may be chosen for one failure."""

    @property
    def is_over(self) -> bool:
        """Whether nothing more can be chosen."""
        return len(self.trials) == self.number_of_tries or any(
            trial.outcome is not Outcome.NOT_SOLVED for trial in self.trials
        )

    @property
    def points(self) -> float:
        """What everything together counts."""
        return sum(trial.outcome.value for trial in self.trials)

    @property
    def text(self) -> str:
        """The episode in words for a language model."""
        tried = "; ".join(
            f"{trial.plan.name}: {trial.outcome.name.lower().replace('_', ' ')}"
            for trial in self.trials
        )
        return f"{json.dumps(self.failure.known)}\nTried: {tried or 'nothing yet'}"


@dataclass(kw_only=True)
class Decision:
    """A plan and why it was chosen."""

    plan: Plan
    """The plan."""

    because: str
    """The reason, with the note, case or rule behind it."""

    raw_replies: list[str] = field(default_factory=list)
    """Everything the language model said."""

    usage: Usage = field(default_factory=Usage)
    """What it has cost."""


# %% the solutions


class Solution(ABC):
    """Decides what to do about failures and learns from what came of it."""

    @abstractmethod
    def decide(self, *, episode: Episode, is_exam: bool) -> Decision:
        """
        :param episode: A failure and what was already tried.
        :param is_exam: Whether nothing is learned from this decision.
        :return: The next plan.
        """

    @abstractmethod
    def learn(self, *, episodes: list[Episode]) -> dict[str, Any]:
        """
        :param episodes: The newest failures, which are over.
        :return: What is worth storing about the learning, its raw replies and its cost.
        """

    @property
    @abstractmethod
    def memory(self) -> str:
        """Everything the solution remembers, as text."""

    @abstractmethod
    def restore(self, *, memory: str, episodes: list[Episode]) -> None:
        """
        Go on after an interruption.

        :param memory: The :attr:`memory` at that time.
        :param episodes: All failures so far.
        """


class RunPrompt(StrEnum):
    """The instructions of the long run, by the name of their file."""

    DECIDE = "decide"
    """The task and the plans, the same for every solution."""

    TRIES_IN_STREAM = "tries_in_stream"
    """That a plan may be chosen several times."""

    TRIES_IN_EXAM = "tries_in_exam"
    """That a plan is chosen only once."""

    FACTS = "facts"
    """The frame around the true facts about the workshop."""

    LAST_PERIOD = "last_period"
    """The true facts about the last period."""

    PLANS = "plans"
    """What the plans do."""

    NOTES_DECIDE = "notes_decide"
    """The notes, as a decision gets them."""

    NOTES_LEARN = "notes_learn"
    """How to keep the notes."""

    @property
    def text(self) -> str:
        """What the file says."""
        return (Path(__file__).parent / "prompts" / f"{self.value}.md").read_text()


@dataclass(kw_only=True)
class WithoutMemory(Solution):
    """A language model that sees only the failure before it."""

    language_model: LanguageModel
    """Who decides."""

    number_of_repeats: int = 3
    """How often it is asked again after an unreadable reply."""

    def describe_task(self, *, tries: str) -> str:
        """
        :param tries: How often a plan may be chosen, in words.
        :return: What every solution with a language model is told about the task.
        """
        vocabulary = CaseVocabulary.from_case_type(
            case_type=Failure, withheld_attribute_names=["plan"]
        )
        return RunPrompt.DECIDE.text.format(
            plans=RunPrompt.PLANS.text,
            number_of_tries=tries,
            attributes="\n".join(
                f"- {attribute.attribute_name}: {' '.join((attribute.meaning or '').split())}"
                for attribute in vocabulary.attributes
            ),
        )

    def recall(self, *, episode: Episode) -> str:
        """
        :param episode: The failure to decide about.
        :return: What the memory says, for the instructions.
        """
        return ""

    def decide(self, *, episode: Episode, is_exam: bool) -> Decision:
        usage, raw_replies = Usage(), []
        available = Plan.available(task=Task(episode.failure.kind.value))
        question = f"The failure:\n{episode.text}"
        tries = (
            RunPrompt.TRIES_IN_EXAM.text
            if is_exam
            else RunPrompt.TRIES_IN_STREAM.text.format(
                number_of_tries=episode.number_of_tries
            )
        )
        instructions = self.describe_task(tries=tries) + self.recall(episode=episode)
        for _ in range(self.number_of_repeats):
            said = self.language_model.ask(
                instructions=instructions,
                question=question,
                usage=usage,
            )
            raw_replies.append(said)
            match read_json_object(text=said):
                case {"plan": str(name), "because": str(because)} if name in {
                    plan.name for plan in available
                }:
                    return Decision(
                        plan=Plan[name],
                        because=because,
                        raw_replies=raw_replies,
                        usage=usage,
                    )
            question += (
                "\n\nYour last reply could not be used. The plans for this task are: "
                + ", ".join(plan.name for plan in available)
            )
        return Decision(
            plan=Plan.CALL_A_PERSON,
            because="no usable reply",
            raw_replies=raw_replies,
            usage=usage,
        )

    def learn(self, *, episodes: list[Episode]) -> dict[str, Any]:
        return {}

    @property
    def memory(self) -> str:
        return ""

    def restore(self, *, memory: str, episodes: list[Episode]) -> None:
        pass


@dataclass(kw_only=True)
class Notes(WithoutMemory):
    """A language model with notes that it writes and tidies itself."""

    notes: str = "(nothing yet)"
    """The notes."""

    most_characters: int = 12000
    """How long the notes may be."""

    episodes: list[Episode] = field(default_factory=list)
    """All failures so far, for looking back."""

    number_to_look_back: int = 25
    """How many earlier failures are shown again while learning."""

    def recall(self, *, episode: Episode) -> str:
        return "\n" + RunPrompt.NOTES_DECIDE.text.format(notes=self.notes)

    def learn(self, *, episodes: list[Episode]) -> dict[str, Any]:
        usage, raw_replies = Usage(), []
        earlier, news = (
            "\n\n".join(episode.text for episode in some) or "none"
            for some in (self.episodes[-self.number_to_look_back :], episodes)
        )
        self.episodes += episodes
        question = (
            f"Your notes:\n{self.notes}\n\nEarlier failures:\n\n{earlier}"
            f"\n\nThe newest failures:\n\n{news}"
        )
        tries = RunPrompt.TRIES_IN_STREAM.text.format(
            number_of_tries=episodes[0].number_of_tries
        )
        for _ in range(self.number_of_repeats):
            said = self.language_model.ask(
                instructions=RunPrompt.NOTES_LEARN.text.format(
                    task=self.describe_task(tries=tries).split(
                        "Answer with exactly one JSON"
                    )[0],
                    most_characters=self.most_characters,
                ),
                question=question,
                usage=usage,
            )
            raw_replies.append(said)
            changed = self.apply(reply=read_json_object(text=said))
            if changed.fault is None:
                self.notes = changed.notes
                break
            question += f"\n\nYour last reply was not used: {changed.fault}"
        return {"raw_replies": raw_replies, "usage": vars(usage)}

    def apply(self, *, reply: dict[str, Any] | str) -> ChangedNotes:
        """
        :param reply: What the language model wants changed.
        :return: The new notes, or what is wrong with the reply.
        """
        match reply:
            case str(fault):
                return ChangedNotes(fault=fault)
            case {"notes": str(notes)}:
                changed = notes
            case {"changes": list(changes), **others}:
                changed = self.notes
                for change in changes:
                    match change:
                        case {"find": str(old), "replace": str(new)} if old:
                            found = changed.count(old)
                        case _:
                            return ChangedNotes(
                                fault='each change needs a "find" and a "replace"'
                            )
                    if found != 1:
                        return ChangedNotes(
                            fault=f"{old!r} occurs {found} times in the notes"
                        )
                    changed = changed.replace(old, new)
                changed = f"{changed}\n{others.get('append', '')}".strip()
            case _:
                return ChangedNotes(fault='it has neither "changes" nor "notes"')
        if len(changed) > self.most_characters:
            return ChangedNotes(
                fault=f"the notes would have {len(changed)} characters, "
                f"{self.most_characters} are allowed"
            )
        return ChangedNotes(notes=changed)

    @property
    def memory(self) -> str:
        return self.notes

    def restore(self, *, memory: str, episodes: list[Episode]) -> None:
        self.notes = memory
        self.episodes = list(episodes)


@dataclass(kw_only=True)
class ChangedNotes:
    """What came of a wish to change the notes."""

    notes: str = ""
    """The new notes."""

    fault: str | None = None
    """What is wrong with the wish, ``None`` when nothing is."""


@dataclass(kw_only=True)
class FactsGiven(WithoutMemory):
    """A language model that is told every true fact a memory could hold.

    It is no rival but a control: what it lacks is not memory.
    """

    facts: str
    """The facts."""

    def recall(self, *, episode: Episode) -> str:
        return RunPrompt.FACTS.text.format(facts=self.facts)


# %% without a language model


@dataclass(kw_only=True)
class LearnedTrees(Solution):
    """Decision trees that guess what a plan will count, learned from all own
    tries.

    In the stream one tree, drawn by lot, decides, so that uncertain plans are tried
    as well; in an exam all trees together decide.
    """

    seed: int
    """The seed of the trees and of the lots."""

    episodes: list[Episode] = field(default_factory=list)
    """All failures so far."""

    trees: ExtraTreesRegressor | None = None
    """The trees, once something was learned."""

    number_of_trees: int = 200
    """How many trees there are."""

    @staticmethod
    def describe(*, failure: Failure, plan: Plan) -> list[float]:
        """
        :param failure: A failure.
        :param plan: A plan for it.
        :return: Both as numbers, a missing measurement as not a number.
        """
        known = failure.known
        numbers = [
            float(known.get(name, np.nan))
            for name in Failure.__dataclass_fields__
            if name not in ("kind", "colour", "ending", "plan")
        ]
        return [
            *numbers,
            float(failure.kind is ObjectKind.CUP),
            *(float(failure.ending is ending) for ending in Ending),
            *(float(failure.colour is colour) for colour in type(failure.colour)),
            *(float(repair.value in plan.value) for repair in Repair),
        ]

    def guess(
        self, *, failure: Failure, plans: list[Plan], is_exam: bool
    ) -> np.ndarray:
        """
        :param failure: A failure.
        :param plans: Plans for it.
        :param is_exam: Whether all trees decide together.
        :return: What each plan is expected to count.
        """
        rows = np.array([self.describe(failure=failure, plan=plan) for plan in plans])
        if is_exam:
            return self.trees.predict(rows)
        lot = np.random.default_rng([self.seed, failure.number]).integers(
            self.number_of_trees
        )
        return self.trees.estimators_[lot].predict(rows)

    def decide(self, *, episode: Episode, is_exam: bool) -> Decision:
        tried = [trial.plan for trial in episode.trials]
        plans = [
            plan
            for plan in Plan.available(task=Task(episode.failure.kind.value))
            if plan is not Plan.CALL_A_PERSON and plan not in tried
        ]
        if self.trees is None:
            lot = np.random.default_rng([self.seed, episode.failure.number, len(tried)])
            return Decision(plan=plans[lot.integers(len(plans))], because="by lot")
        guesses = self.guess(failure=episode.failure, plans=plans, is_exam=is_exam)
        best = int(np.argmax(guesses))
        if guesses[best] <= Outcome.CALLED.value:
            return Decision(plan=Plan.CALL_A_PERSON, because="nothing promises more")
        return Decision(
            plan=plans[best], because=f"expected to count {guesses[best]:.2f}"
        )

    def learn(self, *, episodes: list[Episode]) -> dict[str, Any]:
        self.episodes += episodes
        trials = [
            (episode.failure, trial)
            for episode in self.episodes
            for trial in episode.trials
            if trial.plan is not Plan.CALL_A_PERSON
        ]
        self.trees = ExtraTreesRegressor(
            self.number_of_trees, min_samples_leaf=2, random_state=self.seed, n_jobs=1
        ).fit(
            [
                self.describe(failure=failure, plan=trial.plan)
                for failure, trial in trials
            ],
            [trial.outcome.value for _, trial in trials],
        )
        return {"trials": len(trials)}

    @property
    def memory(self) -> str:
        return f"{len(self.episodes)} failures"

    def restore(self, *, memory: str, episodes: list[Episode]) -> None:
        self.learn(episodes=episodes)
