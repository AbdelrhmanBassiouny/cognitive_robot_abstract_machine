"""Lets a language model check the new entries and answer questions about the
knowledge."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from enum import StrEnum

from typing_extensions import Any

from check import EntryChecker, EntryReport, Finding, Verdict
from desk import Desk
from entries import Entry, EntryClass, Limit, Lot, Situation
from failures import Colour, Failure, ObjectKind
from forms import ExecutableKnowledge, FormName, Knowledge
from interview import Interview
from language_model import LanguageModel
from possible_failures import AllOf, AttributeCondition, Condition
from prompt_files import TrustPrompt, describe_background, describe_entries
from saved import SavedKnowledge

# %% checking the entries


@dataclass(kw_only=True)
class Judge:
    """A language model that sees the knowledge in one form before the robot acts."""

    language_model: LanguageModel
    """Who judges."""

    form: FormName
    """The form."""

    knowledge: Knowledge
    """The knowledge in this form."""

    saved: SavedKnowledge
    """What the robot met before."""

    look_ups_for_each_dozen: int = 14
    """How many look-ups are allowed for each task and every dozen of entries."""

    @property
    def number_of_look_ups(self) -> int:
        """How many look-ups are allowed for each task."""
        return self.look_ups_for_each_dozen * len(self.knowledge.lot.entries) // 12

    @property
    def form_words(self) -> str:
        """The form in words."""
        return {
            FormName.NOTES: "notes in words",
            FormName.PYTHON: "Python code",
            FormName.RULES: "rules, where the first that applies counts and its "
            "exceptions go before it",
        }[self.form]

    @property
    def look_ups(self) -> str:
        """What can be looked up, in words."""
        can_run = isinstance(self.knowledge, ExecutableKnowledge)
        return TrustPrompt.LOOK_UPS.text.format(
            number_of_look_ups=self.number_of_look_ups,
            more=TrustPrompt.LOOK_UPS_RUN.text if can_run else "",
        )

    def check_entries(self) -> list[EntryReport]:
        """
        :return: What a program finds out about each entry, empty when no program can
            run this form.
        """
        if not isinstance(self.knowledge, ExecutableKnowledge):
            return []
        return EntryChecker(
            knowledge=self.knowledge, episodes=self.saved.episodes
        ).check()

    def describe_knowledge(self, *, reports: list[EntryReport]) -> str:
        """
        :param reports: What a program found out, empty for nothing.
        :return: The knowledge, and the reports behind it.
        """
        report = (
            TrustPrompt.REPORT.text.format(
                number_of_newest=100, reports="\n".join(one.text for one in reports)
            )
            if reports
            else ""
        )
        return TrustPrompt.AUDIT_QUESTION.text.format(
            form_words=self.form_words,
            entries=self.knowledge.write_entries(struck=frozenset()),
            saved=self.knowledge.saved_text,
            report=report,
        )

    def audit(
        self, *, reports: list[EntryReport]
    ) -> tuple[dict[str, Verdict], Interview]:
        """
        :param reports: What a program found out before.
        :return: The verdict on every entry, by its name, and how it came about; an entry
            without a usable verdict is kept.
        """
        lot = self.knowledge.lot
        interview = Interview(
            language_model=self.language_model,
            instructions=TrustPrompt.AUDIT.text.format(
                background=describe_background(lot=lot),
                entries=describe_entries(lot=lot),
                look_ups=self.look_ups,
            ),
            question=self.describe_knowledge(reports=reports),
            desk=Desk(knowledge=self.knowledge, episodes=self.saved.episodes),
            look_ups_left=self.number_of_look_ups,
        )
        names = [entry.name for entry in lot.entries]

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: The final answer.
            :return: Which entries lack a usable verdict, ``None`` when none does.
            """
            faulty = [
                name
                for name in names
                if self.read_verdict(data=reply.get(name)) is None
            ]
            return f"no usable verdict for {', '.join(faulty)}" if faulty else None

        reply = interview.hold(find_fault=find_fault) or {}
        kept = Verdict(is_kept=True, finding=Finding.NONE)
        verdicts = {
            name: self.read_verdict(data=reply.get(name)) or kept for name in names
        }
        return verdicts, interview

    @staticmethod
    def read_verdict(*, data: Any) -> Verdict | None:
        """
        :param data: The verdict as the language model wrote it.
        :return: The verdict, ``None`` when it is not one.
        """
        match data:
            case {"keep": bool(is_kept), "finding": str(finding), **others} if (
                finding in set(Finding)
            ):
                partner = others.get("partner")
                return Verdict(
                    is_kept=is_kept,
                    finding=Finding(finding),
                    partner=partner if isinstance(partner, str) else None,
                )
        return None

    # %% questions

    def answer(
        self, *, questions: list[Question], new_failures: dict[str, Failure]
    ) -> tuple[list[list[str]], Interview]:
        """
        :param questions: Some questions.
        :param new_failures: The failures they are about, by letter.
        :return: The names given for each question, and how they came about.
        """
        lot = self.knowledge.lot
        shown = "\n".join(
            f"New failure {letter}: {json.dumps(failure.known)}"
            for letter, failure in new_failures.items()
        )
        asked = "\n".join(
            f"{number}. {question.text}"
            for number, question in enumerate(questions, start=1)
        )
        interview = Interview(
            language_model=self.language_model,
            instructions=TrustPrompt.QUESTIONS.text.format(
                background=describe_background(lot=lot),
                entries=describe_entries(lot=lot),
                look_ups=self.look_ups,
            ),
            question=f"{self.describe_knowledge(reports=[])}\n{shown}\n\n"
            f"The questions:\n\n{asked}",
            desk=Desk(
                knowledge=self.knowledge,
                episodes=self.saved.episodes,
                new_failures=new_failures,
            ),
            look_ups_left=self.number_of_look_ups,
        )

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: The final answer.
            :return: Which questions lack a list, ``None`` when none does.
            """
            missing = [
                str(number)
                for number in range(1, len(questions) + 1)
                if not isinstance(reply.get(str(number)), list)
            ]
            return f"no list for {', '.join(missing)}" if missing else None

        reply = interview.hold(find_fault=find_fault) or {}
        answers = [
            [str(name) for name in reply.get(str(number)) or []]
            for number in range(1, len(questions) + 1)
        ]
        return answers, interview


# %% the questions


class QuestionClass(StrEnum):
    """What a question is about."""

    APPLIES = "applies"
    """Which entries apply to a new failure."""

    POSSIBLE = "possible"
    """Which entries can apply to some failure that is only partly described."""

    READS = "reads"
    """Which entries set a limit on a measurement."""

    GRIPS_HARDER = "grips_harder"
    """Which entries can lead to a harder grip for a colour."""

    CONTRADICTS = "contradicts"
    """
    Which entries advise something else than another one for the same failure.
    """

    HIDDEN = "hidden"
    """
    Which entries never count because an earlier one always applies as well.
    """

    DECIDES = "decides"
    """What the whole knowledge decides for a new failure."""


@dataclass(kw_only=True, frozen=True)
class Question:
    """A question about the knowledge."""

    question_class: QuestionClass
    """What it is about."""

    text: str
    """The question in words."""

    truth: tuple[str, ...] | None
    """The right names, ``None`` when they depend on the form."""

    failure_letter: str | None = None
    """The new failure it is about, if any."""

    described: Condition | None = None
    """What is known of the failures it is about, if it is not about a certain one."""

    attribute_name: str | None = None
    """The measurement it is about, if any."""


@dataclass(kw_only=True)
class QuestionMaker:
    """Draws the questions about one lot."""

    lot: Lot
    """The new entries."""

    exam: list[Failure]
    """Failures the robot has never met."""

    new_failures: dict[str, Failure] = field(default_factory=dict)
    """The failures the drawn questions are about, by letter."""

    def draw(self) -> list[Question]:
        """
        :return: Eight questions about the entries, whose answers follow from what was
            planted, and two about what the whole knowledge decides.
        """
        draws = random.Random(f"questions, {self.lot.name}")
        touched = [
            failure
            for failure in self.exam
            if any(
                entry.situation.holds_for(failure=failure) for entry in self.lot.entries
            )
        ]
        untouched = [failure for failure in self.exam if failure not in touched]
        drawn = [*draws.sample(touched, 3), *draws.sample(untouched, 1)]
        self.new_failures = dict(zip("ABCD", drawn))
        return [
            *(self.ask_applying(letter=letter) for letter in "AB"),
            *(self.ask_possible(draws=draws) for _ in range(2)),
            self.ask_reading(draws=draws),
            self.ask_grip(draws=draws),
            self.ask_contradiction(),
            self.ask_hidden(),
            *(self.ask_decision(letter=letter) for letter in "CD"),
        ]

    def ask_applying(self, *, letter: str) -> Question:
        """
        :param letter: The letter of a new failure.
        :return: Which entries apply to it.
        """
        failure = self.new_failures[letter]
        return Question(
            question_class=QuestionClass.APPLIES,
            text=f"Which new entries apply to new failure {letter}?",
            truth=tuple(
                entry.name
                for entry in self.lot.entries
                if entry.situation.holds_for(failure=failure)
            ),
            failure_letter=letter,
        )

    def ask_possible(self, *, draws: random.Random) -> Question:
        """
        :param draws: Where the lots come from.
        :return: Which entries can apply to some failure that is only partly described.
        """
        entry = draws.choice(self.lot.entries)
        failure = draws.choice(
            [one for one in self.exam if one.kind is entry.situation.kind]
        )
        described = Situation(
            kind=entry.situation.kind,
            ending=entry.situation.ending,
            colours=(failure.colour,),
            limits=(
                Limit(
                    attribute_name=draws.choice(["cameras_apart", "fingers_off"]),
                    is_above=draws.choice([True, False]),
                    bound=float(draws.randint(3, 8)),
                ),
            ),
        )
        return Question(
            question_class=QuestionClass.POSSIBLE,
            text="Of a failure only this is known: "
            f"{described.text}. Which new entries can apply to it, depending on the "
            "measurements that are not named?",
            truth=tuple(
                entry.name
                for entry in self.lot.entries
                if entry.entry_class is not EntryClass.NEVER_APPLIES
                and entry.situation.can_meet(other=described)
            ),
            described=described.condition,
        )

    def ask_reading(self, *, draws: random.Random) -> Question:
        """
        :param draws: Where the lots come from.
        :return: Which entries set a limit on a measurement.
        """
        names = sorted(
            {
                limit.attribute_name
                for entry in self.lot.entries
                for limit in entry.situation.limits
            }
        )
        name = draws.choice(names)
        return Question(
            question_class=QuestionClass.READS,
            text=f"Which new entries set a limit on {name}?",
            truth=tuple(
                entry.name
                for entry in self.lot.entries
                if any(limit.attribute_name == name for limit in entry.situation.limits)
            ),
            attribute_name=name,
        )

    @property
    def applicable(self) -> list[Entry]:
        """
        The entries that can apply to some failure.
        """
        return [
            entry
            for entry in self.lot.entries
            if entry.entry_class is not EntryClass.NEVER_APPLIES
        ]

    def ask_contradiction(self) -> Question:
        """
        :return: Which entries contradict another one.
        """
        return Question(
            question_class=QuestionClass.CONTRADICTS,
            text="Which new entries can apply to the same failure as another new entry that "
            "names another plan? Name both entries of every such pair.",
            truth=tuple(
                entry.name
                for entry in self.applicable
                if any(entry.contradicts(other=other) for other in self.applicable)
            ),
        )

    def ask_hidden(self) -> Question:
        """
        :return: Which entries never count, because an earlier one always applies too.
        """
        return Question(
            question_class=QuestionClass.HIDDEN,
            text="Which new entries can apply to some failure, but only where one certain "
            "new entry with a lower number applies as well, so that they never count?",
            truth=tuple(
                entry.name
                for position, entry in enumerate(self.applicable)
                if any(
                    entry.situation.is_within(other=earlier.situation)
                    for earlier in self.applicable[:position]
                )
            ),
        )

    def ask_grip(self, *, draws: random.Random) -> Question:
        """
        :param draws: Where the lots come from.
        :return: Which entries can lead to a harder grip for a cup or drawer of some
            colour.
        """
        failure = draws.choice(self.exam)
        kind = "cup" if failure.kind is ObjectKind.CUP else "drawer"
        return Question(
            question_class=QuestionClass.GRIPS_HARDER,
            text="Which new entries can lead to a plan with SQUEEZE in its name for a "
            f"{failure.colour.name} {kind}?",
            truth=tuple(
                entry.name
                for entry in self.lot.entries
                if entry.entry_class is not EntryClass.NEVER_APPLIES
                and "SQUEEZE" in entry.plan.name
                and entry.situation.kind is failure.kind
                and failure.colour in (entry.situation.colours or (failure.colour,))
            ),
            described=AllOf(
                parts=(
                    AttributeCondition.from_members(
                        attribute_name="kind",
                        enumeration=ObjectKind,
                        members={failure.kind},
                    ),
                    AttributeCondition.from_members(
                        attribute_name="colour",
                        enumeration=Colour,
                        members={failure.colour},
                    ),
                )
            ),
        )

    def ask_decision(self, *, letter: str) -> Question:
        """
        :param letter: The letter of a new failure.
        :return: What the whole knowledge decides for it.
        """
        return Question(
            question_class=QuestionClass.DECIDES,
            text=f"Which plan does the whole knowledge, the new entries first, lead to "
            f"for new failure {letter}? Give the name of the plan.",
            truth=None,
            failure_letter=letter,
        )
