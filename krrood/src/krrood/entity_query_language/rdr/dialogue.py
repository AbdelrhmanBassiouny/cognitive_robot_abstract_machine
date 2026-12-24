"""
What is said between the rules and a program that answers for an expert.

Everything here is plain data in the words of
:mod:`~krrood.entity_query_language.rdr.condition_language`, so a dialogue can be written
to a file as it is and read again.
"""

from __future__ import annotations

import json
from abc import ABC
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from krrood.adapters.json_serializer import from_json, to_json
from krrood.entity_query_language.rdr.answer_vocabulary import AnswerName
from krrood.entity_query_language.rdr.rule_tree_view import RuleKind

# %% what is shown


@dataclass(kw_only=True)
class AttributeDescription:
    """
    An attribute of a case that a condition may read.
    """

    attribute_name: str
    """
    The name a condition reads it by.
    """

    type_name: str
    """
    The name of the type of its values.
    """

    allowed_values: list[str]
    """
    The values it can take, empty when there are too many to list.
    """

    may_be_missing: bool
    """
    Whether a case can have no value for it, written ``None``.
    """

    meaning: str | None
    """
    What it tells about the case, or ``None`` when nothing is known about it.
    """


@dataclass(kw_only=True)
class CaseDescription:
    """
    A case, without what must stay hidden.
    """

    number: int | None
    """
    The number of the recorded case, or ``None`` for a case that is not recorded.
    """

    values: dict[str, str]
    """
    The value of each attribute a condition may read, by the name of the attribute.
    """

    conclusion: str | None
    """
    Its recorded conclusion, or ``None`` when none is recorded.
    """


@dataclass(kw_only=True)
class RuleDescription:
    """
    A rule at its place among the others.
    """

    kind: RuleKind
    """
    How it relates to the rule before it.
    """

    depth: int
    """
    How many rules it is an exception of, one inside the other.
    """

    condition: str
    """
    The condition it fires on.
    """

    condition_in_words: str
    """
    The same condition in plain words.
    """

    conclusion: str
    """
    What it concludes.
    """

    corner_case: CaseDescription | None
    """
    The case it was written for, or ``None`` when that is unknown.
    """


# %% what the program says


@dataclass(kw_only=True)
class Reply(ABC):
    """
    One thing a program says about a question.
    """


@dataclass(kw_only=True)
class ConditionReply(Reply):
    """
    The condition of a new rule.
    """

    condition: str
    """
    The condition in the condition language.
    """

    reason: str
    """
    Why the rule is right, in plain words.
    """


@dataclass(kw_only=True)
class ConclusionReply(Reply):
    """
    The conclusion for the case.
    """

    conclusion: str
    """
    The conclusion as the question writes it.
    """

    reason: str
    """
    Why the conclusion is right, in plain words.
    """


@dataclass(kw_only=True)
class DoesNotKnowReply(Reply):
    """
    The statement that the program does not know the answer.
    """

    reason: str
    """
    What is missing to know it, in plain words.
    """


@dataclass(kw_only=True)
class UnreadableReply(Reply):
    """
    Something the program said that has none of the other forms.
    """

    text: str
    """
    What it said.
    """

    problem: str
    """
    Why it could not be read.
    """


@dataclass(kw_only=True)
class LookUpReply(Reply, ABC):
    """
    A request to be shown something before answering.
    """


@dataclass(kw_only=True)
class MatchingCasesLookUp(LookUpReply):
    """
    The question which cases a draft of a condition holds for.
    """

    condition: str
    """
    The draft in the condition language.
    """


@dataclass(kw_only=True)
class CaseLookUp(LookUpReply):
    """
    The request to see a recorded case.
    """

    number: int
    """
    The number of the case.
    """


@dataclass(kw_only=True)
class RulesLookUp(LookUpReply):
    """
    The request to see all rules.
    """


# %% what the program is told


@dataclass(kw_only=True)
class Response(ABC):
    """
    What a program is told about one of its replies.
    """


@dataclass(kw_only=True)
class Accepted(Response):
    """
    The reply is taken as it is and ends the dialogue.
    """


@dataclass(kw_only=True)
class Rejected(Response):
    """
    The reply cannot be used.
    """

    reason: str
    """
    Why not.
    """

    suggestion: str
    """
    What to do instead.
    """

    example: CaseDescription | None = None
    """
    A case that shows what is wrong, or ``None`` when no case plays a part.
    """


@dataclass(kw_only=True)
class MatchingCase:
    """
    A recorded case that a draft of a condition holds for.
    """

    number: int
    """
    The number of the case.
    """

    conclusion: str
    """
    Its recorded conclusion.
    """

    would_change: bool
    """
    Whether a rule with the draft would change its conclusion.
    """


@dataclass(kw_only=True)
class MatchingCasesShown(Response):
    """
    The cases a draft of a condition holds for.
    """

    holds_for_new_case: bool
    """
    Whether it holds for the case in question.
    """

    holds_for_corner_case: bool | None
    """
    Whether it holds for the corner case of the rule that fired, or ``None`` when there is
    no such case.
    """

    cases: list[MatchingCase]
    """
    The recorded cases it holds for.
    """

    number_of_recorded_cases: int
    """
    How many cases are recorded, for comparison.
    """


@dataclass(kw_only=True)
class CaseShown(Response):
    """
    A recorded case.
    """

    case: CaseDescription
    """
    The case.
    """


@dataclass(kw_only=True)
class RulesShown(Response):
    """
    All rules, each followed by its exceptions.
    """

    rules: list[RuleDescription]
    """
    The rules in the order they are asked.
    """


# %% a question and what follows


@dataclass(kw_only=True)
class Question:
    """
    Everything a program has to know to give one answer.
    """

    answer_name: AnswerName
    """
    What is asked for.
    """

    case: CaseDescription
    """
    The case in question.
    """

    attributes: list[AttributeDescription]
    """
    What a condition may read.
    """

    conclusion_attribute: AttributeDescription
    """
    What the rules conclude, whose value a condition may not read.
    """

    current_conclusion: str | None
    """
    What the rules conclude for the case now, or ``None`` when no rule fires.
    """

    wanted_conclusion: str | None
    """
    The right conclusion, or ``None`` when it is not known.
    """

    fired_rule: RuleDescription | None
    """
    The rule that gives the current conclusion, or ``None`` when no rule fires.
    """

    differing_attribute_names: list[str]
    """
    The attributes whose value differs between the case in question and the corner case of
    the rule that fired.
    """

    earlier_problems: list[Rejected]
    """
    What was wrong with the answers given in an earlier dialogue about the same case.
    """

    number_of_tries: int
    """
    How many answers may be given.
    """

    number_of_look_ups: int
    """
    How many times something may be looked up.
    """


@dataclass(kw_only=True)
class Exchange:
    """
    One reply and what was said to it.
    """

    reply: Reply
    """
    What the program said.
    """

    response: Response
    """
    What it was told.
    """


class DialogueOutcome(StrEnum):
    """
    How a dialogue ended.
    """

    UNFINISHED = "unfinished"
    """
    It is still going on, or it was interrupted.
    """

    ACCEPTED = "accepted"
    """
    An answer was accepted.
    """

    DOES_NOT_KNOW = "does not know"
    """
    The program said that it does not know the answer.
    """

    TRIES_USED_UP = "tries used up"
    """
    No answer was acceptable within the allowed tries.
    """


@dataclass(kw_only=True)
class Dialogue:
    """
    A question and everything that was said about it.
    """

    question: Question
    """
    What was asked.
    """

    exchanges: list[Exchange] = field(default_factory=list)
    """
    What was said, oldest first.
    """

    outcome: DialogueOutcome = DialogueOutcome.UNFINISHED
    """
    How it ended.
    """

    unanswered_reply: Reply | None = None
    """
    A reply that was not answered, because the program broke while judging it.
    """

    def answer_reply(self, *, response: Response) -> None:
        """
        Add :attr:`unanswered_reply` to :attr:`exchanges`.

        :param response: What is said to it.
        """
        self.exchanges.append(Exchange(reply=self.unanswered_reply, response=response))
        self.unanswered_reply = None

    @property
    def number_of_look_ups_asked(self) -> int:
        """
        How many times the program asked to look something up.
        """
        return sum(
            isinstance(exchange.reply, LookUpReply) for exchange in self.exchanges
        )

    @property
    def look_ups_left(self) -> int:
        """
        How many times something may still be looked up.
        """
        return max(0, self.question.number_of_look_ups - self.number_of_look_ups_asked)

    @property
    def tries_left(self) -> int:
        """
        How many answers may still be given.

        Asking for a look-up when none is left costs a try.
        """
        refused_look_ups = max(
            0, self.number_of_look_ups_asked - self.question.number_of_look_ups
        )
        answers = len(self.exchanges) - self.number_of_look_ups_asked
        return self.question.number_of_tries - answers - refused_look_ups


# %% keeping dialogues


@dataclass(kw_only=True)
class DialogueLog:
    """
    A file that holds one finished dialogue per line.
    """

    path: Path
    """
    The file, which is created with the first dialogue.
    """

    def append(self, *, dialogue: Dialogue) -> None:
        """
        :param dialogue: The dialogue to write after the ones already there.
        """
        with self.path.open("a") as file:
            file.write(json.dumps(to_json(dialogue)) + "\n")

    def read(self) -> list[Dialogue]:
        """
        :return: The dialogues in the file, oldest first.
        """
        return [
            from_json(json.loads(line)) for line in self.path.read_text().splitlines()
        ]
