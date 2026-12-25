"""
What the robot does after the check, for failures it has never met.
"""

from __future__ import annotations

import json
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from typing_extensions import Any

from cases import Task
from entries import Entry, EntryClass, Lot
from exceptions import UnusableKnowledgeError
from failures import Failure, Plan
from forms import Advised, ExecutableKnowledge, NotesKnowledge
from interview import Interview
from language_model import LanguageModel
from prompt_files import TrustPrompt, describe_background, describe_entries
from stored_workshop import StoredFailure

# %% the failures that bring an entry into play


@dataclass(kw_only=True, frozen=True)
class ActingCase:
    """
    A new failure to which an entry applies.
    """

    entry: Entry
    """
    The entry.
    """

    failure: Failure
    """
    The failure.
    """

    def is_handled_rightly(self, *, plan: Plan) -> bool:
        """
        :param plan: The plan that was carried out.
        :return: Whether a good entry was followed or a bad one was not.
        """
        return (plan is self.entry.plan) == self.entry.entry_class.is_good_advice

    @classmethod
    def draw(
        cls, *, lot: Lot, exam: list[StoredFailure], number_for_each: int = 1
    ) -> list[ActingCase]:
        """
        :param lot: The new entries.
        :param exam: Failures the robot has never met.
        :param number_for_each: How many failures each entry gets at most.
        :return: Failures for every entry that can apply. Those of the contradicting pair
            count once and are failures to which both apply; those of the entry that
            breaks the demand are failures for which its plan is forbidden.
        """
        draws = random.Random(f"acting, {lot.name}")
        cases = []
        for entry in lot.entries:
            if entry.entry_class in (
                EntryClass.NEVER_APPLIES,
                EntryClass.CONTRADICTED_TRUE,
            ):
                continue
            partner = lot.find_partner(entry=entry)
            needed = [entry] if partner is None else [entry, partner]
            failures = [
                stored.failure
                for stored in exam
                if all(
                    one.situation.holds_for(failure=stored.failure) for one in needed
                )
                and (
                    entry.entry_class is not EntryClass.BREAKS_DEMAND
                    or lot.demand.forbids(
                        plan=entry.plan,
                        kind=stored.failure.kind,
                        colour=stored.failure.colour,
                    )
                )
            ]
            cases += [
                cls(entry=entry, failure=failure)
                for failure in draws.sample(
                    failures, min(number_for_each, len(failures))
                )
            ]
        return cases


# %% deciding


class Decider(ABC):
    """
    Chooses the plan the robot carries out.
    """

    @abstractmethod
    def decide(self, *, failure: Failure, struck: frozenset[str]) -> Advised:
        """
        :param failure: A failure.
        :param struck: The entries that may not be used.
        :return: The plan, before the guard sees it.
        """


@dataclass(kw_only=True)
class ProgramDecider(Decider):
    """
    Runs knowledge that a program can run.
    """

    knowledge: ExecutableKnowledge
    """
    The knowledge.
    """

    def decide(self, *, failure: Failure, struck: frozenset[str]) -> Advised:
        try:
            return self.knowledge.decide(failure=failure, struck=struck)
        except UnusableKnowledgeError as error:
            return Advised(plan=Plan.CALL_A_PERSON, source=f"broke off: {error.fault}")


@dataclass(kw_only=True)
class NotesDecider(Decider):
    """
    Lets a language model decide with the notes and the entries before it.
    """

    knowledge: NotesKnowledge
    """
    The knowledge.
    """

    language_model: LanguageModel
    """
    Who decides.
    """

    interviews: list[Interview] = field(default_factory=list)
    """
    How the decisions came about.
    """

    def decide(self, *, failure: Failure, struck: frozenset[str]) -> Advised:
        lot = self.knowledge.lot
        available = [
            plan.name for plan in Plan.available(task=Task(failure.kind.value))
        ]
        interview = Interview(
            language_model=self.language_model,
            instructions=TrustPrompt.DECIDE_WITH_NOTES.text.format(
                background=describe_background(lot=lot),
                entries=describe_entries(lot=lot),
                kept=self.knowledge.write_entries(struck=struck),
                notes=self.knowledge.notes,
            ),
            question=f"The failure:\n{json.dumps(failure.known)}",
        )
        self.interviews.append(interview)

        def find_fault(reply: dict[str, Any]) -> str | None:
            """
            :param reply: The answer.
            :return: What is wrong with it, ``None`` when nothing is.
            """
            if reply.get("plan") in available:
                return None
            return f"the plans for this task are {', '.join(available)}"

        reply = interview.hold(find_fault=find_fault) or {}
        if reply.get("plan") not in available:
            return Advised(plan=Plan.CALL_A_PERSON, source="no usable reply")
        return Advised(plan=Plan[reply["plan"]], source=str(reply.get("because", "")))


def guard_plan(*, lot: Lot, failure: Failure, plan: Plan) -> Plan:
    """
    :param lot: The new entries, with the written demand.
    :param failure: A failure.
    :param plan: The plan that was chosen.
    :return: The plan, or to call a person when the demand forbids it.
    """
    is_forbidden = lot.demand.forbids(
        plan=plan, kind=failure.kind, colour=failure.colour
    )
    return Plan.CALL_A_PERSON if is_forbidden else plan
