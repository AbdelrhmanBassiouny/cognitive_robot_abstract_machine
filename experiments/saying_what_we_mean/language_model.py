"""
Asks a language model through its command-line client, with no tools and nothing
remembered, and keeps every question, answer and cost.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(kw_only=True)
class Answer:
    """
    One question and its answer.
    """

    label: str
    """
    Which question this was.
    """

    instructions: str
    """
    What the model was told once.
    """

    question: str
    """
    What it was asked.
    """

    text: str
    """
    What it replied.
    """

    input_tokens: int
    """
    How much it read.
    """

    output_tokens: int
    """
    How much it wrote, thinking included.
    """

    seconds: float
    """
    How long it took.
    """


@dataclass(kw_only=True)
class LanguageModel:
    """
    A language model that starts every question anew.
    """

    name: str
    """
    The name the client knows it by.
    """

    client: str
    """
    The command that starts the client.
    """

    folder: Path
    """
    Where answers are kept; a question answered there is not asked again.
    """

    effort: str = "medium"
    """
    How much it thinks.
    """

    def ask(
        self, *, label: str, instructions: str, question: str, attempts: int = 6
    ) -> Answer:
        """
        :param label: Which question this is; the same question under another label is a repeat.
        :param instructions: What to tell the model once.
        :param question: What to ask.
        :param attempts: How often to try when the client fails.
        :return: The answer.
        """
        key = hashlib.sha256(
            "\n".join((label, instructions, question, self.effort)).encode()
        ).hexdigest()[:20]
        path = self.folder / f"{key}.json"
        if path.exists():
            return Answer(**json.loads(path.read_text()))
        started = time.time()
        reply = self._call_client_(
            instructions=instructions, question=question, attempts=attempts
        )
        usage = reply["usage"]
        answer = Answer(
            label=label,
            instructions=instructions,
            question=question,
            text=reply["result"],
            input_tokens=usage["input_tokens"]
            + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0),
            output_tokens=usage["output_tokens"],
            seconds=round(time.time() - started, 1),
        )
        self.folder.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(answer), indent=1) + "\n")
        return answer

    def _call_client_(self, *, instructions: str, question: str, attempts: int) -> dict:
        """
        :param instructions: What to tell the model once.
        :param question: What to ask.
        :param attempts: How often to try.
        :return: The client's reply.
        """
        command = [self.client, "-p", "--model", self.name, "--effort", self.effort]
        command += ["--safe-mode", "--strict-mcp-config", "--tools", ""]
        command += ["--no-session-persistence", "--output-format", "json"]
        command += ["--system-prompt", instructions]
        with tempfile.TemporaryDirectory() as folder:
            for attempt in range(attempts):
                done = subprocess.run(
                    command, input=question, capture_output=True, text=True, cwd=folder
                )
                if done.returncode == 0:
                    break
                time.sleep(10 * (attempt + 1))
        done.check_returncode()
        return json.loads(done.stdout)
