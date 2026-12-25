"""
The cases that the programs about rules learned from cases are given.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from krrood.symbol_graph.symbol_graph import Symbol


class Verdict(StrEnum):
    """
    What should be done with a part.
    """

    KEEP = "keep"
    """
    Nothing is wrong with it.
    """

    COOL = "cool"
    """
    It is hot.
    """

    SCRAP = "scrap"
    """
    It is hot and heavy.
    """


@dataclass(kw_only=True, eq=False)
class Report:
    """
    One part, as a rule sees it.
    """

    number: int
    """
    Which part.
    """

    temperature: float
    """
    How hot it is.
    """

    weight: float
    """
    How heavy it is.
    """

    verdict: Verdict | None = None
    """
    What should be done, which the rules have to say.
    """


@dataclass(kw_only=True, eq=False)
class KnownReport(Report, Symbol):
    """
    The same, of a class whose things the engine keeps track of.
    """


def true_verdict(*, report: Report) -> Verdict:
    """
    :param report: A report.
    :return: What should be done, decided in Python.
    """
    if report.temperature <= 70:
        return Verdict.KEEP
    return Verdict.SCRAP if report.weight > 5 else Verdict.COOL


def make_reports(*, count: int) -> list[Report]:
    """
    :param count: How many.
    :return: Reports with all three verdicts among the first five.
    """
    return [
        Report(
            number=index,
            temperature=40.0 + (index * 37) % 50,
            weight=1.0 + (index * 13) % 7,
        )
        for index in range(count)
    ]
