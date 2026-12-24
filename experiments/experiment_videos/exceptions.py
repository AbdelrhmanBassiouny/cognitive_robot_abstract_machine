"""
What can go wrong while the pictures of an experiment are drawn.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.exceptions import DataclassException

# %% text


@dataclass
class TextDoesNotFit(DataclassException):
    """
    Raised when a text is longer than the room it is written in, so that nothing is ever
    cut off or written over something else.
    """

    text: str
    """
    The text.
    """

    room: str
    """
    The room it has, in words.
    """

    def error_message(self) -> str:
        return f"The text {self.text!r} does not fit into {self.room}."

    def suggest_correction(self) -> str:
        return "Say it shorter, or give it more room."


# %% runs


@dataclass
class ReplayDiffers(DataclassException):
    """
    Raised when a run simulated again does not end as the counted one, so that it is
    never shown as a counted run.
    """

    case_name: str
    """
    The name of the case.
    """

    method_name: str
    """
    The name of the method.
    """

    def error_message(self) -> str:
        return (
            f"The replay of {self.method_name!r} on {self.case_name!r} differs from "
            "the counted run."
        )

    def suggest_correction(self) -> str:
        return (
            "Use the versions the experiment was counted with, or draw the next case."
        )


# %% videos


@dataclass
class VideoOutOfBounds(DataclassException):
    """
    Raised when a finished video is too short, too long or too large to be shown.
    """

    seconds: float
    """
    How long it is.
    """

    size: int
    """
    How large it is, in bytes.
    """

    def error_message(self) -> str:
        return f"The video lasts {self.seconds:.0f} s and has {self.size} bytes."

    def suggest_correction(self) -> str:
        return "Say more or less, or change its bit rate."
