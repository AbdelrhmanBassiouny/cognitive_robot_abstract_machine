"""
Makes the command line program ask the language model once for each call.

By itself the program goes on asking, up to three more times, when a reply reaches its
longest length; each request is paid for, and in the end the reply is thrown away.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from enum import StrEnum

from typing_extensions import Any

from language_model import LanguageModel

# %% what the program writes


class EventType(StrEnum):
    """
    The lines of the program that are read here, by their type.
    """

    ASSISTANT = "assistant"
    """
    A part of the reply.
    """

    RESULT = "result"
    """
    The last line, about the whole call.
    """


class ReplyEnd(StrEnum):
    """
    Why a language model stopped writing.
    """

    FINISHED = "end_turn"
    """
    It had said everything.
    """

    TOO_LONG = "max_tokens"
    """
    The reply reached its longest length.
    """


class ProgramEnd(StrEnum):
    """
    Why the program ended, as far as it matters here.
    """

    COMPLETED = "completed"
    """
    The reply was finished and cost less than the limit.
    """

    LIMIT_REACHED = "budget_exhausted"
    """
    The first request has cost more than the limit, so that there is no second one.
    """


@dataclass(kw_only=True, frozen=True)
class WrittenEvents:
    """
    Everything the program has written about one call, one event on each line.
    """

    events: list[dict[str, Any]]
    """
    The events in their order.
    """

    @classmethod
    def from_lines(cls, *, text: str) -> WrittenEvents:
        """
        :param text: What the program wrote.
        :return: The events in it.
        """
        lines = [line for line in text.splitlines() if line.startswith("{")]
        return cls(events=[json.loads(line) for line in lines])

    @property
    def last(self) -> dict[str, Any]:
        """
        The line about the whole call, empty when the program ended before it.
        """
        results = [one for one in self.events if one["type"] == EventType.RESULT]
        return results[-1] if results else {}

    @property
    def is_answered(self) -> bool:
        """
        Whether the language model has written a reply, a finished one or one that is too
        long.
        """
        return self.last.get("terminal_reason") in set(ProgramEnd) and self.last.get(
            "stop_reason"
        ) in set(ReplyEnd)

    @property
    def reply(self) -> str:
        """
        What the language model said, nothing when its reply was too long.
        """
        if self.last["stop_reason"] == ReplyEnd.TOO_LONG:
            return ""
        return "".join(
            block["text"]
            for event in self.events
            if event["type"] == EventType.ASSISTANT
            for block in event["message"]["content"]
            if block["type"] == "text"
        )

    @property
    def tokens(self) -> dict[str, int]:
        """
        What was read and written, under the names :class:`Usage` knows.
        """
        used = self.last["modelUsage"].values()
        names = {
            "input_tokens": "inputTokens",
            "cache_creation_input_tokens": "cacheCreationInputTokens",
            "cache_read_input_tokens": "cacheReadInputTokens",
            "output_tokens": "outputTokens",
        }
        return {
            ours: sum(one[theirs] for one in used) for ours, theirs in names.items()
        }

    def to_answer(self) -> dict[str, Any]:
        """
        :return: The line about the whole call, with the reply and the tokens, which it
            leaves out when the limit is reached.
        """
        return self.last | {"result": self.reply, "usage": self.tokens}


# %% the program


@dataclass(kw_only=True)
class SingleRequestProgram(LanguageModel):
    """
    The command line program, ended by a limit on money after its first request.
    """

    most_dollars_before_second_request: float = 0.01
    """
    What has to be spent for the program to stop; every reply of the longest length costs
    more.
    """

    def list_output_options(self) -> list[str]:
        """
        As :meth:`LanguageModel.list_output_options`, but every line about the call is
        written, since the last one leaves out the reply when the limit is reached.
        """
        return [
            "--output-format",
            "stream-json",
            "--verbose",
            "--max-budget-usd",
            str(self.most_dollars_before_second_request),
        ]

    def list_switches(self) -> dict[str, str]:
        """
        As :meth:`LanguageModel.list_switches`; without the first one the language model
        would be told how little money is left, and hurry.
        """
        return super().list_switches() | {
            "CLAUDE_CODE_DISABLE_ATTACHMENTS": "1",
            "CLAUDE_CODE_THINKING_DISPLAY_UPDATES": "0",
        }

    def run_program(
        self, *, instructions: str, question: str
    ) -> subprocess.CompletedProcess[str]:
        """
        As :meth:`LanguageModel.run_program`; a call counts as done as soon as there is
        a reply, also when it is too long.
        """
        done = super().run_program(instructions=instructions, question=question)
        written = WrittenEvents.from_lines(text=done.stdout)
        if not written.is_answered:
            return subprocess.CompletedProcess(
                args=done.args,
                returncode=done.returncode or 1,
                stdout=json.dumps(written.last),
                stderr=done.stderr,
            )
        return subprocess.CompletedProcess(
            args=done.args,
            returncode=0,
            stdout=json.dumps(written.to_answer()),
            stderr=done.stderr,
        )
