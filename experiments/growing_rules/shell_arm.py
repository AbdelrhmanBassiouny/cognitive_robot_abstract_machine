"""A language model at the interactive shell, which runs apart from everything
else.

The shell runs what is typed, so its process has no network, no rights,
no credentials and sees neither the other cases nor this experiment.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import pexpect
from typing_extensions import Any

from language_model import LanguageModel, Prompt, Usage, read_json_object
from practice_questions import PracticeQuestion

# %% the shell


@dataclass(kw_only=True)
class ShellSession:
    """A shell that asks one question, driven through a terminal."""

    krrood_source: Path
    """The source folder of the version of ``krrood`` that has the shell."""

    folder: Path
    """The only folder the shell can write to."""

    terminal: pexpect.spawn = field(init=False)
    """The terminal the shell runs in."""

    @property
    def is_closed(self) -> bool:
        """Whether the shell has closed."""
        return (self.folder / "closed").exists()

    def open(self, *, question: PracticeQuestion, case: dict[str, Any]) -> str:
        """
        :param question: The question.
        :param case: The case in question and its repair.
        :return: What the screen shows first.
        """
        here = Path(__file__).parent
        repository = here.parent.parent
        shutil.copytree(self.krrood_source, self.folder / "krrood_source")
        for name in ("practice_cases.py", "shell_question.py"):
            shutil.copy(here / name, self.folder)
        shutil.copy(question.rules_path, self.folder / "rules.py")
        (self.folder / "question.json").write_text(json.dumps(case))
        subprocess.run(["chown", "-R", "nobody:nogroup", str(self.folder)], check=True)
        inside = (
            f"mount --bind {self.folder} /mnt"
            f" && mount -t tmpfs none {repository}/experiments"
            " && cd /mnt && exec setpriv --reuid=65534 --regid=65534 --clear-groups"
            " env -i PATH=/usr/bin HOME=/mnt TERM=dumb IPY_TEST_SIMPLE_PROMPT=1"
            " PYTHONPATH=/mnt/krrood_source:/mnt"
            f" {repository}/.venv/bin/python /mnt/shell_question.py /mnt"
        )
        self.terminal = pexpect.spawn(
            "unshare",
            ["--mount", "--net", "sh", "-c", inside],
            encoding="utf-8",
            dimensions=(200, 160),
            timeout=120,
        )
        return self.read_screen()

    def read_screen(self) -> str:
        """
        :return: What appeared until the shell waits for input or closes.
        """
        shown = ""
        waited = 0.0
        while not self.is_closed and waited < 120:
            found = self.terminal.expect(
                [r"(In \[\d+\]|\.\.\.): $", pexpect.TIMEOUT, pexpect.EOF], timeout=0.5
            )
            if found == 0:
                shown += self.terminal.before + self.terminal.after
                break
            waited += 0.5
        else:
            shown += (
                self.terminal.before if isinstance(self.terminal.before, str) else ""
            )
        return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\r", "", shown)

    def finish(self, *, cases: list[dict[str, Any]]) -> list[bool] | None:
        """Hand over the other cases to the closed shell's process.

        :param cases: All cases.
        :return: For each case whether the accepted condition holds, or
            ``None`` when no condition was accepted.
        """
        if not self.is_closed:
            self.terminal.sendcontrol("c")
            self.terminal.sendline("exit()")
            self.read_screen()
        draft = self.folder / "draft.json"
        draft.write_text(json.dumps(cases))
        draft.rename(self.folder / "cases.json")
        self.terminal.expect(pexpect.EOF)
        result = self.folder / "holds_for.json"
        if not result.exists():
            raise SystemExit(f"The shell failed: {self.terminal.before}")
        return json.loads(result.read_text())


# %% the language model at the shell


@dataclass(kw_only=True)
class ShellAnswer:
    """What a language model did at the shell."""

    typed: list[str] = field(default_factory=list)
    """The lines it typed, ``^D`` for Ctrl-D."""

    hand_ins: int = 0
    """How many times it handed in an answer."""

    reason: str | None = None
    """The words given with the last answer handed in."""

    holds_for: list[bool] | None = None
    """For each stored case whether the accepted condition holds."""

    screen: str = ""
    """Everything the screen showed."""

    usage: Usage = field(default_factory=Usage)
    """What the replies have cost."""


@dataclass(kw_only=True)
class ShellTypist:
    """Lets a language model answer questions at the shell."""

    language_model: LanguageModel
    """Who types."""

    krrood_source: Path
    """The source folder of the version of ``krrood`` that has the shell."""

    attributes: str
    """What the measurements mean."""

    number_of_steps: int = 10
    """How many lines may be typed for one question."""

    def answer(
        self,
        *,
        question: PracticeQuestion,
        case: dict[str, Any],
        cases: list[dict[str, Any]],
    ) -> ShellAnswer:
        """
        :param question: The question.
        :param case: The case in question and its repair.
        :param cases: All stored cases, which the shell never sees while it is open.
        :return: What was done and what came out.
        """
        instructions = Prompt.SHELL.text.format(
            task=Prompt.TASK.text,
            number_of_steps=self.number_of_steps,
            attributes=self.attributes,
        )
        answer = ShellAnswer()
        with tempfile.TemporaryDirectory() as folder:
            session = ShellSession(
                krrood_source=self.krrood_source, folder=Path(folder)
            )
            answer.screen = session.open(question=question, case=case)
            for step in range(self.number_of_steps):
                left = self.number_of_steps - step
                said = self.language_model.ask(
                    instructions=instructions,
                    question=f"The screen:\n{answer.screen}\n\nReplies left: {left}.",
                    usage=answer.usage,
                )
                answer.screen += self.type_reply(
                    said=said, session=session, answer=answer
                )
                if session.is_closed:
                    break
            answer.holds_for = session.finish(cases=cases)
        return answer

    def type_reply(
        self, *, said: str, session: ShellSession, answer: ShellAnswer
    ) -> str:
        """
        :param said: What the language model replied.
        :param session: The shell.
        :param answer: What was done so far, which is brought up to date.
        :return: What appeared on the screen.
        """
        reply = read_json_object(text=said)
        match reply:
            case {"press": "ctrl-d"}:
                answer.typed.append("^D")
                session.terminal.sendeof()
            case {"type": str(line)} if "\n" not in line:
                answer.typed.append(line)
                session.terminal.sendline(line)
            case _:
                answer.typed.append(said)
                return "\n(That reply was not readable; nothing was typed.)\nIn [?]: "
        if answer.typed[-1] == "^D" or answer.typed[-1].lstrip().startswith("%cond"):
            answer.hand_ins += 1
            answer.reason = str(reply.get("reason", "")) or answer.reason
        return session.read_screen()
