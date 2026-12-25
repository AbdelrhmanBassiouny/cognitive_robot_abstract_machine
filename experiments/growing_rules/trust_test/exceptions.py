"""
What can go wrong in the trust test.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.exceptions import DataclassException


@dataclass(kw_only=True)
class NothingLeftToDrawError(DataclassException):
    """
    Raised when no attempt gives a lot whose entries fit together.
    """

    lot_number: int
    """
    The lot.
    """

    def error_message(self) -> str:
        return f"The entries of lot {self.lot_number} do not fit together"

    def suggest_correction(self) -> str:
        return "take fewer lots from this workshop"


@dataclass(kw_only=True)
class NotReadableError(DataclassException):
    """
    Raised when a program cannot tell what a piece of a program text means.
    """

    text: str
    """
    The piece.
    """

    def error_message(self) -> str:
        return f"The checker cannot read this: {self.text}"

    def suggest_correction(self) -> str:
        return "compare one attribute at a time with a number, a named value or None"


@dataclass(kw_only=True)
class UnusableKnowledgeError(DataclassException):
    """
    Raised when knowledge that a language model wrote cannot be run.
    """

    fault: str
    """
    What is wrong with it.
    """

    def error_message(self) -> str:
        return self.fault

    def suggest_correction(self) -> str:
        return "let the language model that wrote it correct it"
