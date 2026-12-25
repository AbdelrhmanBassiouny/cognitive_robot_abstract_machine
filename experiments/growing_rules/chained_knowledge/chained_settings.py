"""
What may be changed about each solution in the gate, and what is tried.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from pathlib import Path

from typing_extensions import Any, Self

from count import SolutionName

# %% the settings


class PageLayout(StrEnum):
    """
    What stands on the page that is given to a reader of the notes.
    """

    STATION = "station"
    """
    The entries about one station.
    """

    CHAIN = "chain"
    """
    Also those about every station it is built like, and what holds everywhere.
    """


class Guide(StrEnum):
    """
    How it is explained to whoever writes entries down how names and exceptions work.
    """

    SHORT = "short"
    """
    In one sentence.
    """

    EXAMPLES = "examples"
    """
    Also with examples.
    """


@dataclass(kw_only=True, frozen=True)
class Settings:
    """
    What may be changed about a solution.
    """

    def change(self, *, changes: dict[str, Any]) -> Self:
        """
        :param changes: New values by the names of the settings.
        :return: The settings with them.
        """
        kinds = {name: type(value) for name, value in self.describe().items()}
        # What comes from a file is text where a setting is one of a few choices.
        return replace(
            self, **{name: kinds[name](value) for name, value in changes.items()}
        )

    def describe(self) -> dict[str, Any]:
        """
        :return: The value of each setting by its name.
        """
        return asdict(self)


@dataclass(kw_only=True, frozen=True)
class ModelAloneSettings(Settings):
    """
    For the model that reads the entries as they came.
    """

    parts: int = 1
    """
    In how many parts it reads them.

    The number of parts is the same at both sizes.
    """

    readings: int = 1
    """
    How often it reads each part.
    """


@dataclass(kw_only=True, frozen=True)
class NotesSettings(Settings):
    """
    For the notes.
    """

    sorted_at_once: int = 100
    """
    For how many entries cards are written at once.
    """

    layout: PageLayout = PageLayout.STATION
    """
    What stands on a page.
    """

    readings: int = 1
    """
    How often each page is read.
    """


@dataclass(kw_only=True, frozen=True)
class WritingSettings(Settings):
    """
    For Python and for the rules, which may change the same things.
    """

    entries_at_once: int = 40
    """
    How many entries are written down at once.
    """

    guide: Guide = Guide.SHORT
    """
    How names and exceptions are explained.
    """


# %% what is tried


@dataclass(kw_only=True)
class SettingsToTry:
    """
    For each solution what the gate tries, fixed before it begins.
    """

    changes: dict[SolutionName, list[dict[str, Any]]]
    """
    One item for each try: what is changed about the best settings so far.
    """

    @classmethod
    def load(cls) -> Self:
        """
        :return: What the file says.
        """
        path = Path(__file__).parent / "settings_to_try.json"
        return cls(
            changes={
                SolutionName(name): some
                for name, some in json.loads(path.read_text()).items()
            }
        )

    @staticmethod
    def make_first(*, solution: SolutionName) -> Settings:
        """
        :param solution: A solution with prompts of its own.
        :return: The settings with which its tries begin.
        """
        return {
            SolutionName.MODEL_ALONE: ModelAloneSettings(),
            SolutionName.NOTES: NotesSettings(),
            SolutionName.PYTHON: WritingSettings(),
            SolutionName.RULES: WritingSettings(),
        }[solution]
