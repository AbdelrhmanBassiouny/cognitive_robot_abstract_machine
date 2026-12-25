"""
What can go wrong in the test with knowledge that builds on itself.
"""

from __future__ import annotations

from dataclasses import dataclass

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
