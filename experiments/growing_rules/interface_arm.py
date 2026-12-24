"""A language model that answers through the new interface."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import StrEnum

from typing_extensions import Any

from krrood.entity_query_language.rdr.dialogue import (
    CaseLookUp,
    ConditionReply,
    Dialogue,
    DoesNotKnowReply,
    MatchingCasesLookUp,
    Reply,
    RulesLookUp,
    UnreadableReply,
)
from krrood.entity_query_language.rdr.program_interface import ProgramInterface
from language_model import LanguageModel, Prompt, Usage, read_json_object


class RuleText(StrEnum):
    """How the rules are shown."""

    BOTH = "both"
    """In the condition language and in words."""

    LANGUAGE = "condition"
    """Only in the condition language."""

    WORDS = "condition_in_words"
    """Only in words."""


@dataclass(kw_only=True)
class LanguageModelProgram(ProgramInterface):
    """Passes a dialogue to a language model and reads what it replies."""

    withheld_attribute_names: list[str] = field(default_factory=list)
    """Nothing, since the practice cases hold nothing hidden."""

    language_model: LanguageModel
    """Who is asked."""

    rule_text: RuleText = RuleText.BOTH
    """How the rules are shown."""

    words_first: bool = False
    """Whether the language model first says the rule in words, in a call of
    its own."""

    usage: Usage = field(default_factory=Usage)
    """What the answers have cost."""

    words: str | None = field(init=False, default=None)
    """The rule in words, once it was said."""

    raw_replies: list[str] = field(init=False, default_factory=list)
    """Everything the language model said, word for word."""

    def reply_to(self, *, dialogue: Dialogue) -> Reply:
        question = self.write_dialogue(dialogue=dialogue)
        task = Prompt.TASK.text
        if self.words_first:
            if self.words is None:
                self.words = self.say(
                    instructions=Prompt.WORDS_FIRST.text.format(task=task),
                    question=question,
                )
            question += (
                "\n\nYou said about the missing rule, in plain words:\n"
                f"{self.words}\nNow write it as a condition."
            )
        look_ups = Prompt.LOOK_UPS.text if self.number_of_look_ups else ""
        return self.read_reply(
            text=self.say(
                instructions=Prompt.INTERFACE.text.format(task=task, look_ups=look_ups),
                question=question,
            )
        )

    def say(self, *, instructions: str, question: str) -> str:
        """
        :param instructions: What stays the same between questions.
        :param question: The question.
        :return: The reply, which is also kept.
        """
        text = self.language_model.ask(
            instructions=instructions, question=question, usage=self.usage
        )
        self.raw_replies.append(text)
        return text

    def write_dialogue(self, *, dialogue: Dialogue) -> str:
        """
        :param dialogue: A dialogue.
        :return: It as text for the language model.
        """
        lines = ["The question:"]
        question = self.simplify(data=asdict(dialogue.question))
        question.pop("number_of_tries")
        question.pop("number_of_look_ups")
        lines += [
            f'"{name}": {json.dumps(value, ensure_ascii=False)}'
            for name, value in question.items()
        ]
        for exchange in dialogue.exchanges:
            reply = self.simplify(data=asdict(exchange.reply))
            response = self.simplify(data=asdict(exchange.response))
            lines += [
                "",
                f"You replied: {json.dumps(reply, ensure_ascii=False)}",
                f"{type(exchange.response).__name__}: "
                f"{json.dumps(response, ensure_ascii=False)}",
            ]
        lines += ["", f"Tries left: {dialogue.tries_left}."]
        if self.number_of_look_ups:
            lines[-1] += f" Look-ups left: {dialogue.look_ups_left}."
        return "\n".join(lines)

    def simplify(self, *, data: Any) -> Any:
        """
        :param data: Plain data.
        :return: The data without empty entries and without the way of showing rules
            that is not wanted.
        """
        if isinstance(data, list):
            return [self.simplify(data=entry) for entry in data]
        if not isinstance(data, dict):
            return data
        left_out = {
            RuleText.BOTH: None,
            RuleText.LANGUAGE: RuleText.WORDS,
            RuleText.WORDS: RuleText.LANGUAGE,
        }[self.rule_text]
        return {
            name: self.simplify(data=value)
            for name, value in data.items()
            if value is not None
            and value != []
            and not (name == left_out and "corner_case" in data)
        }

    def read_reply(self, *, text: str) -> Reply:
        """
        :param text: What the language model said.
        :return: The reply it stands for.
        """
        found = read_json_object(text=text)
        match found:
            case str():
                return UnreadableReply(text=text, problem=found)
            case {"look_up": "matching_cases", "condition": str(condition)}:
                return MatchingCasesLookUp(condition=condition)
            case {"look_up": "case", "number": int(number)}:
                return CaseLookUp(number=number)
            case {"look_up": "rules"}:
                return RulesLookUp()
            case {"does_not_know": str(reason)}:
                return DoesNotKnowReply(reason=reason)
            case {"condition": str(condition), "reason": str(reason)}:
                return ConditionReply(condition=condition, reason=reason)
        return UnreadableReply(
            text=text, problem="it has none of the forms the instructions name"
        )
