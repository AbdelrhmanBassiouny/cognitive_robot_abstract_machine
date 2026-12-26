"""
The records of experiments, read from saved files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from typing_extensions import Any, Self

from experiment_videos.exceptions import ExperimentNotRecorded

# %% files


class RecordFile(StrEnum):
    """
    The files they are saved in, one document in each line.
    """

    EXPERIMENTS = "experiments.jsonl"
    PROBLEMS = "problems.jsonl"
    INSIGHTS = "insights.jsonl"

    def read_documents(self, *, folder: Path) -> list[dict[str, Any]]:
        """
        :param folder: Where the files are.
        :return: The documents of this one.
        """
        lines = (folder / self).read_text().splitlines()
        return [json.loads(line) for line in lines if line.strip()]


# %% what is recorded


@dataclass(kw_only=True, frozen=True)
class ProblemRecord:
    """
    A problem an experiment met.
    """

    title: str
    """
    The problem in one sentence.
    """

    explanation: str
    """
    What it is and what follows from it.
    """

    example: str
    """
    A case of it.
    """

    severity: str
    """
    What it does to the work, in one word.
    """

    found_in: tuple[str, ...]
    """
    The identifiers of the experiments that met it.
    """

    @classmethod
    def from_json(cls, *, document: dict[str, Any]) -> Self:
        """
        :param document: A saved document.
        :return: The problem.
        """
        data = document["data"]
        return cls(
            title=data["title"],
            explanation=data.get("what", ""),
            example=data.get("example", ""),
            severity=data.get("severity", ""),
            found_in=tuple(data.get("foundIn", ())),
        )


@dataclass(kw_only=True, frozen=True)
class InsightRecord:
    """
    Something learned.
    """

    title: str
    """
    It in one sentence.
    """

    consequence: str
    """
    What follows from it.
    """

    address: str
    """
    Where it comes from.
    """

    @classmethod
    def from_json(cls, *, document: dict[str, Any]) -> Self:
        """
        :param document: A saved document.
        :return: The insight.
        """
        data = document["data"]
        return cls(
            title=data["title"],
            consequence=data.get("so", ""),
            address=data.get("url", ""),
        )


@dataclass(kw_only=True, frozen=True)
class ExperimentRecord:
    """
    What is recorded about one experiment.
    """

    identifier: str
    """
    Its identifier.
    """

    title: str
    """
    Its title.
    """

    question: str
    """
    What was asked.
    """

    compared: tuple[str, ...]
    """
    What was compared.
    """

    verdict: str
    """
    What came out.
    """

    limits: str
    """
    What the result cannot say.
    """

    potential: str
    """
    How good this could get.
    """

    next_step: str
    """
    What could be done next.
    """

    judged: str
    """
    Whether somebody else checked the experiment.
    """

    recounted: str
    """
    Whether the numbers were counted again.
    """

    address: str
    """
    Where its report is.
    """

    problems: list[ProblemRecord] = field(default_factory=list)
    """
    The problems it met.
    """

    insights: list[InsightRecord] = field(default_factory=list)
    """
    The insights that come from its report.
    """

    @classmethod
    def from_json(cls, *, document: dict[str, Any]) -> Self:
        """
        :param document: A saved document.
        :return: The experiment, without its problems and insights.
        """
        data = document["data"]
        return cls(
            identifier=document["id"],
            title=data["title"],
            question=data["question"],
            compared=tuple(data["compared"]),
            verdict=data["verdict"],
            limits=data["limits"],
            potential=data["potential"],
            next_step=data["next"],
            judged=data["judged"],
            recounted=data["recounted"],
            address=data["url"],
        )


# %% all of them


@dataclass(kw_only=True)
class ExperimentRecords:
    """
    The saved records.
    """

    folder: Path
    """
    Where the saved files are.
    """

    def read_all(self) -> list[ExperimentRecord]:
        """
        :return: Every experiment with its problems and insights.
        """
        problems = [
            ProblemRecord.from_json(document=document)
            for document in RecordFile.PROBLEMS.read_documents(folder=self.folder)
        ]
        insights = [
            InsightRecord.from_json(document=document)
            for document in RecordFile.INSIGHTS.read_documents(folder=self.folder)
        ]
        experiments = [
            ExperimentRecord.from_json(document=document)
            for document in RecordFile.EXPERIMENTS.read_documents(folder=self.folder)
        ]
        for experiment in experiments:
            experiment.problems.extend(
                problem
                for problem in problems
                if experiment.identifier in problem.found_in
            )
            experiment.insights.extend(
                insight
                for insight in insights
                if insight.address and insight.address == experiment.address
            )
        return experiments

    def find(self, *, identifier: str) -> ExperimentRecord:
        """
        :param identifier: The identifier of an experiment.
        :return: Its record.
        :raises ExperimentNotRecorded: If there is none.
        """
        for experiment in self.read_all():
            if experiment.identifier == identifier:
                return experiment
        raise ExperimentNotRecorded(identifier=identifier)
