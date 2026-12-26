"""
Finds numbers that are said or shown but stand in no source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from experiment_videos.exceptions import NumbersWithoutSource


@dataclass(kw_only=True)
class NumberCheck:
    """
    Compares the digits in a telling with those in its sources.

    It finds invented and mistyped numbers. A number that stands in a source but is told
    about the wrong thing has to be found by a reader.
    """

    sources: list[Path]
    """
    The files the numbers come from.
    """

    explained_numbers: dict[str, str] = field(default_factory=dict)
    """
    Numbers that stand in no source, and where each comes from.
    """

    @staticmethod
    def numbers_in(*, text: str) -> list[float]:
        """
        :param text: A text.
        :return: The numbers in it.
        """
        return [
            float(found.replace(",", ""))
            for found in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)
        ]

    def check(self, *, texts: list[str]) -> None:
        """
        :param texts: Everything said or shown.
        :raises NumbersWithoutSource: If a number is neither in a source nor explained.
        """
        known = {float(number) for number in self.explained_numbers}
        for source in self.sources:
            known.update(self.numbers_in(text=source.read_text()))
        unknown = [
            f"{number:g} in {text!r}"
            for text in texts
            for number in self.numbers_in(text=text)
            if number not in known
        ]
        if unknown:
            raise NumbersWithoutSource(numbers=unknown)
