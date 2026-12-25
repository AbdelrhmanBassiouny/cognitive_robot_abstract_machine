"""
Asks a language model until it gives an answer that can be used.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from typing_extensions import Any, Callable

from desk import Desk
from language_model import LanguageModel, Usage, read_json_object

# %% one interview


@dataclass(kw_only=True)
class Interview:
    """
    One task for a language model, with look-ups and corrections on the way.
    """

    language_model: LanguageModel
    """
    Who is asked.
    """

    instructions: str
    """
    What stays the same in the whole interview.
    """

    question: str
    """
    The task and, below it, everything that was said since.
    """

    desk: Desk | None = None
    """
    Who answers look-ups, ``None`` when there are none.
    """

    look_ups_left: int = 14
    """
    How many look-ups are still allowed.
    """

    corrections_left: int = 3
    """
    How often an answer that cannot be used may be corrected.
    """

    raw_replies: list[str] = field(default_factory=list)
    """
    Everything the language model said.
    """

    usage: Usage = field(default_factory=Usage)
    """
    What it has cost.
    """

    def hold(
        self,
        *,
        find_fault: Callable[[dict[str, Any]], str | None],
        read_reply: Callable[..., dict[str, Any] | str] = read_json_object,
    ) -> dict[str, Any] | None:
        """
        :param find_fault: Says what is wrong with an answer, ``None`` when nothing is.
        :param read_reply: Takes the answer out of what was said.
        :return: The first answer without a fault, or the last one with a fault; ``None``
            when nothing could be read.
        """
        answer = None
        while True:
            said = self.language_model.ask(
                instructions=self.instructions,
                question=self.question,
                usage=self.usage,
            )
            self.raw_replies.append(said)
            reply = read_reply(text=said)
            is_look_up = isinstance(reply, dict) and "look_ups" in reply
            if self.desk and self.look_ups_left and is_look_up:
                self.answer_look_ups(look_ups=reply["look_ups"])
                continue
            fault = reply if isinstance(reply, str) else find_fault(reply)
            if isinstance(reply, dict):
                answer = reply
            if fault is None or not self.corrections_left:
                return answer
            self.corrections_left -= 1
            self.question += (
                f"\n\nYour last answer was:\n{said}\n\nIt was not used: {fault}"
            )

    def answer_look_ups(self, *, look_ups: Any) -> None:
        """
        :param look_ups: What the language model wants to look up; what goes beyond the
            allowed number stays unanswered.
        """
        wanted = look_ups if isinstance(look_ups, list) else [look_ups]
        for look_up in wanted[: self.look_ups_left]:
            self.question += (
                f"\n\nYou looked up: {json.dumps(look_up)}\n"
                f"{self.desk.answer(look_up=look_up)}"
            )
        self.look_ups_left -= min(len(wanted), self.look_ups_left)
        self.question += f"\n\nLook-ups left: {self.look_ups_left}"
        if not self.look_ups_left:
            self.question += ". Give your final answer now."
