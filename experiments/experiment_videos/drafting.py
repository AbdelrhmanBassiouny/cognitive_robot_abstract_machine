"""
A first telling of an experiment made from its record alone, to be bettered by a person.

A record holds no reason why its question matters, no worked example, no recommendation
and no task for the owner. The draft says so instead of filling the gap.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from krrollywood.narration import NarratedLine

from experiment_videos.evidence import NumberCheck
from experiment_videos.figures import NamedRow, RowFigure
from experiment_videos.record import ExperimentRecord
from experiment_videos.story import Chapter, FigureChapter
from experiment_videos.telling import ExperimentTelling, Part


@dataclass(kw_only=True)
class RecordDraft:
    """
    Tells one experiment in the words of its record.
    """

    record: ExperimentRecord
    """
    The record.
    """

    sources: list[Path]
    """
    The files its numbers stand in.
    """

    most_rows: int = 3
    """
    How many problems or insights are shown; the others are counted.
    """

    def tell(self) -> ExperimentTelling:
        """
        :return: The draft.
        """
        record = self.record
        compared = ", against ".join(record.compared)
        return ExperimentTelling(
            identifier=record.identifier,
            title=record.title,
            result_sentence=record.verdict,
            chapters={
                Part.QUESTION: self.make_part(
                    part=Part.QUESTION,
                    rows=[NamedRow(lead="Asked", heading=record.question)],
                    missing="The record does not say why this matters for a real use.",
                ),
                Part.WHAT_RAN: self.make_part(
                    part=Part.WHAT_RAN,
                    rows=[NamedRow(lead="Compared", heading=compared)],
                    missing="The record holds no example of what ran.",
                ),
                Part.RESULT: self.make_part(
                    part=Part.RESULT,
                    rows=[
                        NamedRow(lead="Result", heading=record.verdict),
                        NamedRow(lead="Limits", heading=record.limits),
                        NamedRow(
                            lead="Checked",
                            heading=f"Judge: {record.judged}. "
                            f"Counted again: {record.recounted}",
                        ),
                    ],
                ),
                Part.INSIGHTS: self.make_part(
                    part=Part.INSIGHTS,
                    rows=[
                        NamedRow(
                            lead="Learned",
                            heading=insight.title,
                            explanation=insight.consequence,
                        )
                        for insight in record.insights
                    ],
                    missing="" if record.insights else "The record names no insight.",
                ),
                Part.PROBLEMS: self.make_part(
                    part=Part.PROBLEMS,
                    rows=[
                        NamedRow(
                            lead=problem.severity.capitalize() or "Problem",
                            heading=problem.title,
                            explanation=problem.explanation,
                        )
                        for problem in record.problems
                    ],
                    missing="" if record.problems else "The record names no problem.",
                ),
                Part.NEXT_STEPS: self.make_part(
                    part=Part.NEXT_STEPS,
                    rows=[NamedRow(lead="Next", heading=record.next_step)],
                ),
                Part.POTENTIAL: self.make_part(
                    part=Part.POTENTIAL,
                    rows=[NamedRow(lead="Potential", heading=record.potential)],
                ),
                Part.RECOMMENDATIONS: self.make_part(
                    part=Part.RECOMMENDATIONS,
                    rows=[],
                    missing="The record holds no recommendation.",
                ),
                Part.OWNER_TASKS: self.make_part(
                    part=Part.OWNER_TASKS,
                    rows=[],
                    missing="The record names no task for you.",
                ),
            },
            number_check=NumberCheck(sources=self.sources),
            origin=(f"The record of the experiment: {record.address}",),
        )

    def make_part(
        self, *, part: Part, rows: list[NamedRow], missing: str = ""
    ) -> list[Chapter]:
        """
        :param part: The part.
        :param rows: What the record says about it.
        :param missing: What it does not say, empty for nothing.
        :return: The chapter of the part.
        """
        shown = rows[: self.most_rows]
        footer = missing
        if len(rows) > len(shown):
            footer = f"More in the record: {len(rows) - len(shown)}"
        if not rows:
            shown, footer = [NamedRow(lead="Missing", heading=missing)], ""
        said = [
            NarratedLine(written=text)
            for row in shown
            for text in (row.heading, row.explanation)
            if text
        ]
        if footer:
            said.append(NarratedLine(written=footer))
        return [
            FigureChapter(
                title=part,
                subtitle=self.record.title,
                lines=tuple(said),
                take_away=footer,
                figure=RowFigure(rows=shown, footer=footer),
            )
        ]
