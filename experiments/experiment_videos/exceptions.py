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


@dataclass(kw_only=True)
class PartMissing(DataclassException):
    """
    Raised when a telling leaves out one of the parts every video has, so that nothing
    the record does not cover is passed over in silence.
    """

    part_words: str
    """
    The name of the part.
    """

    def error_message(self) -> str:
        return f"Nothing is told about {self.part_words!r}."

    def suggest_correction(self) -> str:
        return "Tell it, or say that the record does not cover it."


# %% records and numbers


@dataclass(kw_only=True)
class ExperimentNotRecorded(DataclassException):
    """
    Raised when the saved records hold no experiment with an identifier.
    """

    identifier: str
    """
    The identifier.
    """

    def error_message(self) -> str:
        return f"No experiment {self.identifier!r} is in the saved records."

    def suggest_correction(self) -> str:
        return "Save the records again, or check the identifier."


@dataclass(kw_only=True)
class NumbersWithoutSource(DataclassException):
    """
    Raised when a number is said or shown that stands in none of the sources.
    """

    numbers: list[str]
    """
    Each number with the text it stands in.
    """

    def error_message(self) -> str:
        return "These numbers stand in no source: " + "; ".join(self.numbers)

    def suggest_correction(self) -> str:
        return "Correct them, or explain where they come from in explained_numbers."


@dataclass(kw_only=True)
class NoSuitableProblem(DataclassException):
    """
    Raised when no random problem is small enough and long enough to be shown.
    """

    def error_message(self) -> str:
        return "No problem fits the rule for the one that is shown."

    def suggest_correction(self) -> str:
        return "Allow more states or fewer steps, and say so in the video."
