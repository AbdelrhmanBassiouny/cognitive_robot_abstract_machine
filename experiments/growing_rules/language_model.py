"""
Asking a language model through its command line program.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from threading import Lock
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from typing_extensions import Any


class Prompt(StrEnum):
    """
    The instructions a language model can get, by the name of their file.
    """

    TASK = "task"
    INTERFACE = "interface"
    LOOK_UPS = "look_ups"
    WORDS_FIRST = "words_first"
    SHELL = "shell"
    READER = "reader"

    @property
    def text(self) -> str:
        """
        What the file says.
        """
        return (Path(__file__).parent / "prompts" / f"{self.value}.md").read_text()


@dataclass(kw_only=True)
class Usage:
    """
    What asking has cost.
    """

    calls: int = 0
    """
    How many times the language model was asked.
    """

    input_tokens: int = 0
    """
    How many tokens it read, those read again from a store included.
    """

    output_tokens: int = 0
    """
    How many tokens it wrote, its thinking included.
    """

    dollars: float = 0.0
    """
    The price at list prices.
    """

    seconds: float = 0.0
    """
    How long it thought and wrote.
    """

    def add_answer(self, *, answer: dict[str, Any]) -> None:
        """
        :param answer: What the command line program wrote about one call.
        """
        self.calls += 1
        self.input_tokens += sum(
            answer["usage"][kind]
            for kind in (
                "input_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
            )
        )
        self.output_tokens += answer["usage"]["output_tokens"]
        self.dollars += answer["total_cost_usd"]
        self.seconds += answer["duration_ms"] / 1000


@dataclass(kw_only=True)
class LanguageModel:
    """
    A language model without tools, files or memory of its own.
    """

    name: str
    """
    The name the command line program knows it by.
    """

    effort: str
    """
    How long it thinks.
    """

    most_dollars: float
    """
    When this much is spent in one process, nothing more is asked there.
    """

    usage: Usage = field(default_factory=Usage)
    """
    What all questions of this process together have cost.
    """

    transcript: Path | None = None
    """
    The file that gets every question with its reply, one per line.
    """

    most_output_tokens: int | None = None
    """
    How much one reply may write at most, its thinking included; ``None`` for what the
    command line program allows by itself.
    """

    seconds_between_attempts: float = 10.0
    """
    How long the first pause after a call that failed is; every further one is longer by
    as much.
    """

    lock: Lock = field(default_factory=Lock, repr=False)
    """
    Held while a line is written, since questions are asked at the same time.
    """

    def keep_question(self, *, instructions: str, question: str, reply: str) -> None:
        """
        Add a question to the :attr:`transcript`.

        :param instructions: The instructions that came with it.
        :param question: The question.
        :param reply: What the language model said.
        """
        line = {"instructions": instructions, "question": question, "reply": reply}
        with self.lock, self.transcript.open("a") as file:
            file.write(json.dumps(line) + "\n")

    def ask(self, *, instructions: str, question: str, usage: Usage) -> str:
        """
        :param instructions: What stays the same between questions.
        :param question: The question.
        :param usage: Where the cost of this question is added as well.
        :return: The answer.
        """
        if self.usage.dollars > self.most_dollars:
            raise SystemExit("The money for this run is spent.")
        for attempt in range(1, 5):
            done = self.run_program(instructions=instructions, question=question)
            if done.returncode == 0:
                break
            time.sleep(self.seconds_between_attempts * attempt)
        done.check_returncode()
        answer: dict[str, Any] = json.loads(done.stdout)
        with self.lock:
            for total in (self.usage, usage):
                total.add_answer(answer=answer)
        if self.transcript is not None:
            self.keep_question(
                instructions=instructions, question=question, reply=answer["result"]
            )
        return answer["result"]

    def list_output_options(self) -> list[str]:
        """
        :return: What the command line program is told about how to answer.
        """
        return ["--output-format", "json"]

    def list_switches(self) -> dict[str, str]:
        """
        :return: What the command line program finds in its environment besides what is
            there already.
        """
        if self.most_output_tokens is None:
            return {}
        return {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(self.most_output_tokens)}

    def run_program(
        self, *, instructions: str, question: str
    ) -> subprocess.CompletedProcess[str]:
        """
        Call the command line program once.

        :param instructions: What stays the same between questions.
        :param question: The question.
        :return: How the program ended and what it wrote.
        """
        command = [
            "claude",
            "-p",
            "--model",
            self.name,
            "--effort",
            self.effort,
            "--safe-mode",
            "--strict-mcp-config",
            "--tools",
            "",
            "--no-session-persistence",
            *self.list_output_options(),
            "--system-prompt",
            instructions,
        ]
        with tempfile.TemporaryDirectory() as folder:
            return subprocess.run(
                command,
                input=question,
                capture_output=True,
                text=True,
                cwd=folder,
                env=os.environ | self.list_switches(),
            )


def read_json_object(*, text: str) -> dict[str, Any] | str:
    """
    :param text: What a language model said.
    :return: The one JSON object in it, or what is wrong.
    """
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        return "there is no JSON object in it"
    try:
        found = json.loads(text[start : end + 1])
    except json.JSONDecodeError as error:
        return f"it is not one JSON object: {error}"
    return found
