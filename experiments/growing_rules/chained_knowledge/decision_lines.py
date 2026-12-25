"""
The lines a run saves, one for everything that was decided, and how they are read again.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from enum import StrEnum

from typing_extensions import Any, Self

# %% the values


class LineTopic(StrEnum):
    """
    What a line is about.
    """

    FAULT = "fault"
    """
    A planted fault.
    """

    ALARM = "alarm"
    """
    An alarm that found no planted fault.
    """

    CASE = "case"
    """
    A simulated failure.
    """

    NEWCOMER = "newcomer"
    """
    An entry that came at the end.
    """

    WRITING = "writing"
    """
    An entry that was written down in another form.
    """

    USAGE = "usage"
    """
    What a step needed.
    """


class FaultOutcome(StrEnum):
    """
    What became of a planted fault.
    """

    FOUND = "found"
    """
    An alarm named both of its ends.
    """

    MISSED = "missed"
    """
    No alarm did.
    """


class CaseOutcome(StrEnum):
    """
    What is saved about a failure when there is no answer that can be compared.
    """

    NO_ANSWER = "no answer"
    """
    The solution gave none or broke off.
    """


class NewcomerOutcome(StrEnum):
    """
    What was said about an entry that came at the end.
    """

    FAULTY = "brings a fault"
    """
    There was an alarm that names it.
    """

    RIGHT = "brings no fault"
    """
    There was none.
    """


class WritingOutcome(StrEnum):
    """
    How an entry was written down in another form.
    """

    FAITHFUL = "faithful"
    """
    It means the same.
    """

    WRONG = "wrong"
    """
    It means something else or cannot be run.
    """


# %% the lines


@dataclass(kw_only=True, frozen=True)
class DecisionLine:
    """
    What all lines have.
    """

    about: LineTopic
    """
    What it is about.
    """

    decision: str
    """
    What was decided, always as a text.
    """

    because: str
    """
    Why, never empty.
    """

    @classmethod
    def from_json(cls, *, data: dict[str, Any]) -> Self:
        """
        :param data: A line as it was saved.
        :return: The line as an instance of the class for its topic.
        """
        topic = LineTopic(data["about"])
        kind = {
            LineTopic.FAULT: FaultLine,
            LineTopic.ALARM: AlarmLine,
            LineTopic.CASE: CaseLine,
            LineTopic.NEWCOMER: NewcomerLine,
            LineTopic.WRITING: WritingLine,
            LineTopic.USAGE: UsageLine,
        }[topic]
        known = {one.name for one in fields(kind)}
        values = {name: value for name, value in data.items() if name in known}
        return kind(**values | {"about": topic})

    def to_text(self) -> str:
        """
        The line as it is saved.
        """
        return json.dumps({one.name: self.__dict__[one.name] for one in fields(self)})


@dataclass(kw_only=True, frozen=True)
class FaultLine(DecisionLine):
    """
    What became of a planted fault; the decision is a :class:`FaultOutcome`.
    """

    about: LineTopic = LineTopic.FAULT
    """
    Always this topic.
    """

    fault: str
    """
    The kind of fault.
    """

    depth: int
    """
    How many entries are needed to see it.
    """

    entries: list[int]
    """
    These entries.
    """

    is_whole_chain_named: bool
    """
    Whether an alarm named all of them.
    """

    is_kind_named: bool
    """
    Whether it named the right kind.
    """

    is_shown: bool
    """
    Whether a program showed it, for every possible failure.
    """

    @property
    def is_found(self) -> bool:
        """
        Whether it was found.
        """
        return self.decision == FaultOutcome.FOUND


@dataclass(kw_only=True, frozen=True)
class AlarmLine(DecisionLine):
    """
    An alarm that found nothing new; the decision is what the alarm is worth.
    """

    about: LineTopic = LineTopic.ALARM
    """
    Always this topic.
    """

    fault: str
    """
    The kind of fault it calls.
    """

    entries: list[int]
    """
    The entries it names.
    """

    is_false: bool
    """
    Whether it counts against the solution.
    """

    depth: int
    """
    At which depth it counts: how many entries it names, as many as the deepest fault
    needs when it names more.
    """


@dataclass(kw_only=True, frozen=True)
class CaseLine(DecisionLine):
    """
    What is to be done after a failure; the decision is the name of a plan, that nothing
    follows or that it is not certain.
    """

    about: LineTopic = LineTopic.CASE
    """
    Always this topic.
    """

    case: int
    """
    Which failure of the lot it is.
    """

    right_answer: str
    """
    What the entries lead to.
    """

    depth: int
    """
    How many entries are needed for it.
    """

    is_near_limit: bool
    """
    Whether the right answer is that it is not certain.
    """

    works_in_simulation: bool
    """
    Whether the plan worked there.
    """

    is_shown: bool
    """
    Whether a program worked the answer out.
    """

    @property
    def is_right(self) -> bool:
        """
        Whether the answer is the right one.
        """
        return self.decision == self.right_answer


@dataclass(kw_only=True, frozen=True)
class NewcomerLine(DecisionLine):
    """
    What was said about an entry that came at the end; the decision is a
    :class:`NewcomerOutcome`.
    """

    about: LineTopic = LineTopic.NEWCOMER
    """
    Always this topic.
    """

    entry: int
    """
    Its number.
    """

    right_answer: str
    """
    What should have been said.
    """

    depth: int
    """
    How many entries are needed to see the fault.
    """

    seconds: float
    """
    How long writing it down and checking it took.
    """

    is_shown: bool
    """
    Whether a program checked it.
    """

    @property
    def is_right(self) -> bool:
        """
        Whether the right thing was said.
        """
        return self.decision == self.right_answer


@dataclass(kw_only=True, frozen=True)
class WritingLine(DecisionLine):
    """
    How an entry was written down; the decision is a :class:`WritingOutcome`.
    """

    about: LineTopic = LineTopic.WRITING
    """
    Always this topic.
    """

    entry: int
    """
    Its number.
    """

    style: str
    """
    Whether its sentence was strict or everyday.
    """

    @property
    def is_wrong(self) -> bool:
        """
        Whether it means something else now.
        """
        return self.decision == WritingOutcome.WRONG


@dataclass(kw_only=True, frozen=True)
class UsageLine(DecisionLine):
    """
    What a step needed; the decision is the name of the step.
    """

    about: LineTopic = LineTopic.USAGE
    """
    Always this topic.
    """

    input_tokens: int
    """
    How many tokens the language model read.
    """

    output_tokens: int
    """
    How many it wrote.
    """

    dollars: float
    """
    What it cost at list prices.
    """

    seconds: float
    """
    How long it took.
    """
