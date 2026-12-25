"""
Keeps every call of a language model within the money that is allowed for its purpose.
"""

from __future__ import annotations

import fcntl
import json
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum, StrEnum
from pathlib import Path
from uuid import uuid4

from typing_extensions import Any, TextIO

from chained_exceptions import LedgerMissingError, MoneySpentError, NoReplyError
from count import SolutionName
from language_model import LanguageModel, Usage
from single_request import SingleRequestProgram

# %% what may be spent


@dataclass(frozen=True)
class MoneyLimit:
    """
    How much one purpose may cost.
    """

    label: str
    """
    How the purpose is called in the ledger.
    """

    most_dollars: float
    """
    The limit at list prices.
    """


class MoneyPurpose(MoneyLimit, Enum):
    """
    Everything money is allowed for, as the plan says.
    """

    LOST = ("settings of model_alone", 1.74)
    """
    The first call of all, which brought nothing; see log.yaml.
    """

    SETTINGS_MODEL_ALONE = ("settings of model_alone, begun again", 3.75)
    """
    Step 2 of the gate for the model that reads everything as it came.
    """

    SETTINGS_NOTES = ("settings of notes", 3.75)
    """
    Step 2 of the gate for the notes.
    """

    SETTINGS_PYTHON = ("settings of python", 3.75)
    """
    Step 2 of the gate for plain Python.
    """

    SETTINGS_RULES = ("settings of rules", 3.75)
    """
    Step 2 of the gate for the rules.
    """

    NOT_IMPOSSIBLE = ("step 3 of the gate", 2.0)
    """
    Whether the model sees each fault among a few entries.
    """

    DIFFICULTY = ("step 4 of the gate", 9.0)
    """
    Whether the task is neither too easy nor impossible for the notes.
    """

    ONE_LOOK = ("one call about all practice entries", 2.1)
    """
    Whether the model that reads everything already finds nearly all deep faults.
    """

    AFTER_CHANGE = ("step 5 of the gate", 5.16)
    """
    Steps 3 and 4 once more after a change, less what was lost and the one call.
    """

    COUNTED = ("counted runs", 100.0)
    """
    All runs that count.
    """

    @classmethod
    def list_gate(cls) -> list[MoneyPurpose]:
        """
        :return: Every purpose that belongs to the gate.
        """
        return [one for one in cls if one is not cls.COUNTED]


# %% what was spent


class LedgerKey(StrEnum):
    """
    The parts of a line of the ledger.
    """

    PURPOSE = "purpose"
    """
    What the money was for.
    """

    CALL = "call"
    """
    Tells the two lines about one call from those about others.
    """

    RESERVED = "reserved"
    """
    What the call can cost at most, written down before it is made.
    """

    BEGUN = "begun"
    """
    When that was, in seconds as computers count them.
    """

    DOLLARS = "dollars"
    """
    What the call has cost, written down after it.
    """

    CLOSED = "closed"
    """
    Why nothing more may be spent for the purpose.
    """


@dataclass(kw_only=True, frozen=True)
class Spending:
    """
    How much of the money for one purpose is gone.
    """

    spent: float = 0.0
    """
    What finished calls have cost; one that never reported back counts with everything
    that was reserved for it.
    """

    reserved: float = 0.0
    """
    What the calls that are still being answered can cost.
    """

    closed: str | None = None
    """
    Why nothing more may be spent, ``None`` as long as it may.
    """


@dataclass(kw_only=True)
class MoneyLedger:
    """
    A file with every call, which all runs share, also when they run at the same time.

    A call is only made when everything spent so far and the most it can cost stay
    within the limit together. Once a purpose is closed, it stays closed.
    """

    path: Path
    """
    The file; it has to be there, so that nothing spent before is forgotten.
    """

    longest_call: float = 1800.0
    """
    After how many seconds a call that did not report back counts as paid in full.
    """

    pause: float = 0.5
    """
    How many seconds to wait before looking again whether other calls are finished.
    """

    @contextmanager
    def open_alone(self) -> Iterator[TextIO]:
        """
        :return: The file, which nobody else can read or write meanwhile.
        :raises LedgerMissingError: When there is none.
        """
        if not self.path.exists():
            raise LedgerMissingError(path=self.path)
        with self.path.open("r+") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield file

    @staticmethod
    def write_line(*, file: TextIO, purpose: MoneyPurpose, **parts: Any) -> None:
        """
        :param file: The file.
        :param purpose: What the line is about.
        :param parts: What else it says.
        """
        file.seek(0, 2)
        file.write(json.dumps({LedgerKey.PURPOSE: purpose.label, **parts}) + "\n")
        file.flush()

    def add_up(self, *, file: TextIO, purpose: MoneyPurpose) -> Spending:
        """
        :param file: The file.
        :param purpose: A purpose.
        :return: How much of its money is gone.
        """
        file.seek(0)
        lines = [json.loads(line) for line in file]
        own = [one for one in lines if one[LedgerKey.PURPOSE] == purpose.label]
        costs = {
            one[LedgerKey.CALL]: one[LedgerKey.DOLLARS]
            for one in own
            if LedgerKey.DOLLARS in one
        }
        spent, reserved = sum(costs.values()), 0.0
        for one in own:
            if LedgerKey.RESERVED not in one or one[LedgerKey.CALL] in costs:
                continue
            if time.time() - one[LedgerKey.BEGUN] > self.longest_call:
                spent += one[LedgerKey.RESERVED]
            else:
                reserved += one[LedgerKey.RESERVED]
        closed = next(
            (one[LedgerKey.CLOSED] for one in own if LedgerKey.CLOSED in one), None
        )
        return Spending(spent=spent, reserved=reserved, closed=closed)

    def find_spending(self, *, purpose: MoneyPurpose) -> Spending:
        """
        :param purpose: A purpose.
        :return: How much of its money is gone.
        """
        with self.open_alone() as file:
            return self.add_up(file=file, purpose=purpose)

    def reserve(self, *, purpose: MoneyPurpose, dollars: float) -> str:
        """
        Put money aside for a call, and wait for others when only what they put aside is
        in the way.

        :param purpose: What the call is for.
        :param dollars: What it can cost at most.
        :return: What names the call.
        :raises MoneySpentError: When there is not enough left, now and ever after.
        """
        while True:
            with self.open_alone() as file:
                gone = self.add_up(file=file, purpose=purpose)
                if gone.closed is not None:
                    raise MoneySpentError(purpose=purpose.label, because=gone.closed)
                if gone.spent + dollars > purpose.most_dollars:
                    because = (
                        f"{gone.spent:.2f} of {purpose.most_dollars:g} dollars are "
                        f"spent, and the next call can cost {dollars:.2f}"
                    )
                    self.write_line(file=file, purpose=purpose, closed=because)
                    raise MoneySpentError(purpose=purpose.label, because=because)
                if gone.spent + gone.reserved + dollars <= purpose.most_dollars:
                    call = uuid4().hex
                    self.write_line(
                        file=file,
                        purpose=purpose,
                        call=call,
                        reserved=dollars,
                        begun=time.time(),
                    )
                    return call
            time.sleep(self.pause)

    def settle(
        self, *, purpose: MoneyPurpose, call: str, reserved: float, dollars: float
    ) -> None:
        """
        Write down what a call has cost; when that is more than it could, close the
        purpose, since then the prices are wrong.

        :param purpose: What the call was for.
        :param call: What :meth:`reserve` returned.
        :param reserved: What was put aside for it.
        :param dollars: What it has cost.
        """
        with self.open_alone() as file:
            self.write_line(file=file, purpose=purpose, call=call, dollars=dollars)
            if dollars > reserved:
                because = (
                    f"a call has cost {dollars:.2f} dollars and should have cost at "
                    f"most {reserved:.2f}"
                )
                self.write_line(file=file, purpose=purpose, closed=because)


# %% what a call can cost


@dataclass(kw_only=True, frozen=True)
class PriceList:
    """
    The list prices of a language model.
    """

    dollars_for_input: float
    """
    For a million tokens that it reads, at the highest price there is for them.
    """

    dollars_for_output: float
    """
    For a million tokens that it writes.
    """

    fewest_characters_for_a_token: float = 2.0
    """
    So few characters no text here has for one token.
    """

    extra_input_tokens: int = 3000
    """
    What the command line program may add to every question by itself.
    """

    def find_most_dollars(self, *, characters: int, output_tokens: int) -> float:
        """
        :param characters: How long everything is that the language model reads.
        :param output_tokens: How much it may write.
        :return: What the call can cost at most.
        """
        input_tokens = (
            characters / self.fewest_characters_for_a_token + self.extra_input_tokens
        )
        return (
            input_tokens * self.dollars_for_input
            + output_tokens * self.dollars_for_output
        ) / 1e6


@dataclass(kw_only=True)
class PaidLanguageModel(LanguageModel):
    """
    A language model that is only asked when the money for its purpose is enough, however
    long the answer gets.
    """

    purpose: MoneyPurpose
    """
    What it is asked for.
    """

    ledger: MoneyLedger
    """
    Where every call is written down.
    """

    prices: PriceList
    """
    What it costs.
    """

    most_output_tokens: int = 32000
    """
    How much one reply may write at most, its thinking included.
    """

    def run_program(
        self, *, instructions: str, question: str
    ) -> subprocess.CompletedProcess[str]:
        """
        As :meth:`LanguageModel.run_program`, with the money put aside before.

        :raises MoneySpentError: When there is not enough left.
        """
        reserved = self.prices.find_most_dollars(
            characters=len(instructions) + len(question),
            output_tokens=self.most_output_tokens,
        )
        call = self.ledger.reserve(purpose=self.purpose, dollars=reserved)
        done = super().run_program(instructions=instructions, question=question)
        answer = json.loads(done.stdout) if done.stdout.startswith("{") else {}
        # Without a price the call goes on counting with everything put aside for it.
        if "total_cost_usd" in answer:
            self.ledger.settle(
                purpose=self.purpose,
                call=call,
                reserved=reserved,
                dollars=answer["total_cost_usd"],
            )
        return done

    def ask(self, *, instructions: str, question: str, usage: Usage) -> str:
        """
        As :meth:`LanguageModel.ask`.

        :raises NoReplyError: When the reply says nothing.
        """
        said = super().ask(instructions=instructions, question=question, usage=usage)
        if not said:
            raise NoReplyError(most_output_tokens=self.most_output_tokens)
        return said


@dataclass(kw_only=True)
class PaidProgram(PaidLanguageModel, SingleRequestProgram):
    """
    The command line program behind the limits on money.
    """


@dataclass(kw_only=True)
class PaidModelMaker:
    """
    Makes the language model for each purpose, always the same one.
    """

    name: str
    """
    The name the command line program knows it by.
    """

    prices: PriceList
    """
    What it costs.
    """

    ledger: MoneyLedger
    """
    Where every call is written down.
    """

    effort: str = "medium"
    """
    How long it thinks.
    """

    most_output_tokens: int = 32000
    """
    How much one reply may write at most, its thinking included.
    """

    longest_replies: dict[SolutionName, int] = field(default_factory=dict)
    """
    The same for each solution that needs more, because it reads more at once.
    """

    def find_longest_reply(self, *, solution: SolutionName) -> int:
        """
        :param solution: A solution.
        :return: How much one of its replies may write at most.
        """
        return self.longest_replies.get(solution, self.most_output_tokens)

    def make(
        self, *, purpose: MoneyPurpose, most_output_tokens: int | None = None
    ) -> PaidLanguageModel:
        """
        :param purpose: What it is asked for.
        :param most_output_tokens: How much one reply may write at most, ``None`` for
            what :attr:`most_output_tokens` says.
        :return: The language model with the money for this purpose.
        """
        return PaidProgram(
            name=self.name,
            effort=self.effort,
            most_dollars=purpose.most_dollars,
            purpose=purpose,
            ledger=self.ledger,
            prices=self.prices,
            most_output_tokens=most_output_tokens or self.most_output_tokens,
        )
