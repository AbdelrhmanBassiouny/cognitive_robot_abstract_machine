"""
What can go wrong in the test with knowledge that builds on itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from krrood.exceptions import DataclassException


@dataclass(kw_only=True)
class NothingFitsError(DataclassException):
    """
    Raised when nothing can be drawn that fits to what is there.
    """

    lot_number: int
    """
    The lot.
    """

    wanted: str
    """
    What was to be drawn.
    """

    def error_message(self) -> str:
        return f"Lot {self.lot_number}: nothing fits for {self.wanted}"

    def suggest_correction(self) -> str:
        return "draw more often, or ask for fewer entries"


@dataclass(kw_only=True)
class MoneySpentError(DataclassException):
    """
    Raised instead of asking a language model when the answer could cost more than is
    left for its purpose.
    """

    purpose: str
    """
    What the money was for.
    """

    because: str
    """
    Why nothing more is asked.
    """

    def error_message(self) -> str:
        return f"Nothing more is asked for {self.purpose}: {self.because}"

    def suggest_correction(self) -> str:
        return "report what is missing; the limits stand in the plan and do not change"


@dataclass(kw_only=True)
class LedgerMissingError(DataclassException):
    """
    Raised when nobody can tell how much was spent already.
    """

    path: Path
    """
    Where the ledger should be.
    """

    def error_message(self) -> str:
        return f"There is no ledger at {self.path}"

    def suggest_correction(self) -> str:
        return "take it from the repository; an empty one would forget what was spent"


@dataclass(kw_only=True)
class TooEarlyError(DataclassException):
    """
    Raised when a step is started before what has to come first.
    """

    step: str
    """
    The step.
    """

    missing: str
    """
    What has to come first.
    """

    def error_message(self) -> str:
        return f"{self.step} cannot begin yet: {self.missing}"

    def suggest_correction(self) -> str:
        return "carry out the steps of the gate in their order"


@dataclass(kw_only=True)
class OtherEngineError(DataclassException):
    """
    Raised when the rule engine that is running is not the one that was planned.
    """

    planned: str
    """
    The version that was chosen.
    """

    running: str
    """
    The version that is running.
    """

    changed_files: list[str]
    """
    What differs from that version.
    """

    def error_message(self) -> str:
        changed = ", ".join(self.changed_files) or "nothing"
        return (
            f"The engine is version {self.running}, planned is {self.planned}; "
            f"changed since: {changed}"
        )

    def suggest_correction(self) -> str:
        return "install the version in engine.json; README.md says how"


@dataclass(kw_only=True)
class NoReplyError(DataclassException):
    """
    Raised when a language model was asked, was paid and said nothing.
    """

    most_output_tokens: int
    """
    How much the reply was allowed to write, its thinking included.
    """

    def error_message(self) -> str:
        return (
            f"The reply reached its longest length of {self.most_output_tokens} tokens "
            "or was empty"
        )

    def suggest_correction(self) -> str:
        return "ask for less at once; asking the same again costs the same again"
