"""
Counts what came out of the question step.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
from dataclasses import dataclass
from math import sqrt
from pathlib import Path

from typing_extensions import Any, Self

from question_step import Fault, Way


@dataclass(kw_only=True, frozen=True)
class Share:
    """
    A share with the range it can be trusted to.
    """

    count: int
    """
    How many are counted.
    """

    total: int
    """
    Out of how many.
    """

    def __str__(self) -> str:
        """
        The share and its 95 percent range after Wilson.
        """
        if self.total == 0:
            return "none"
        share, spread = self.count / self.total, 1.96**2 / self.total
        middle = (share + spread / 2) / (1 + spread)
        width = (
            1.96
            * sqrt(share * (1 - share) / self.total + spread / 4 / self.total)
            / (1 + spread)
        )
        return (
            f"{self.count}/{self.total} "
            f"({100 * (middle - width):.0f}-{100 * (middle + width):.0f}%)"
        )


@dataclass(kw_only=True)
class WayReport:
    """
    What came out of one way of answering.
    """

    way: Way
    """
    The way.
    """

    answers: list[dict[str, Any]]
    """
    Its answers.
    """

    @classmethod
    def read_all(cls, *, path: Path) -> list[Self]:
        """
        :param path: The file with one answer per line.
        :return: A report for every way in it.
        """
        text = gzip.decompress(path.read_bytes()).decode()
        answers = [json.loads(line) for line in text.splitlines()]
        return [
            cls(way=way, answers=found)
            for way in Way
            if (found := [answer for answer in answers if answer["way"] == way])
        ]

    def count_without(self, *, name: str, faults: list[Fault]) -> Share:
        """
        :param name: ``first_fault`` or ``fault``.
        :param faults: Faults.
        :return: The share of answers with none of them.
        """
        return Share(
            count=sum(answer[name] not in faults for answer in self.answers),
            total=len(self.answers),
        )

    def count_agreement(self, *, name: str) -> tuple[Share, Share]:
        """
        :param name: ``reading`` or ``machine_reading``.
        :return: The share of answers for which the reader agrees about all fresh cases,
            and the share of fresh cases it agrees about.
        """
        readings = [answer[name] for answer in self.answers if answer[name]]
        agreeing = [
            [
                condition == reader
                for condition, reader in zip(
                    reading["condition"], reading["reader"] or [None] * 8
                )
            ]
            for reading in readings
        ]
        return (
            Share(count=sum(all(found) for found in agreeing), total=len(agreeing)),
            Share(
                count=sum(sum(found) for found in agreeing),
                total=sum(len(found) for found in agreeing),
            ),
        )

    @property
    def number_with_python_words(self) -> int:
        """
        How many answers at the shell were handed in with Python's own ``and``, ``or``
        or ``not``, which drops a part of the condition without a word.
        """
        return sum(
            any(
                re.search(r"\b(and|or|not)\b", re.sub(r"'[^']*'|\"[^\"]*\"", "", line))
                for line in answer.get("typed", [])
                if "case_variable" in line
            )
            for answer in self.answers
        )

    def print(self) -> None:
        """
        Print every measure.
        """
        number = len(self.answers)
        priced = [answer for answer in self.answers if answer["usage"]["calls"]]
        print(f"\n{self.way.value} ({number} answers)")
        for name in ("first_fault", "fault"):
            print(
                f"  {name}: usable {self.count_without(name=name, faults=[Fault.NO_CONDITION])}, "
                f"fits {self.count_without(name=name, faults=[fault for fault in Fault if fault is not Fault.NONE])}, "
                + ", ".join(
                    f"{fault.value}: {sum(answer[name] == fault for answer in self.answers)}"
                    for fault in Fault
                )
            )
        for name in ("reading", "machine_reading"):
            answers, cases = self.count_agreement(name=name)
            print(f"  {name}: all eight cases {answers}, cases {cases}")
        unseen = [answer["unseen"] for answer in self.answers]
        before, after = (
            sum(100 * entry[key] / entry["unseen"] for entry in unseen) / number
            for key in ("right_before", "right_after")
        )
        print(f"  unseen cases right: {before:.1f}% before, {after:.1f}% after")
        print(
            f"  replies {sum(answer['usage']['calls'] for answer in priced) / len(priced):.1f}, "
            f"hand-ins {sum(answer['hand_ins'] for answer in self.answers) / number:.2f}, "
            f"output tokens {sum(answer['usage']['output_tokens'] for answer in priced) / len(priced):.0f}, "
            f"dollars {sum(answer['usage']['dollars'] for answer in priced) / len(priced):.3f} per answer; "
            f"reading {sum(answer['reading_usage']['dollars'] for answer in self.answers):.2f} dollars in all"
        )
        print(
            f"  answers with Python's own and/or/not: {self.number_with_python_words}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    for report in WayReport.read_all(path=parser.parse_args().path):
        report.print()
