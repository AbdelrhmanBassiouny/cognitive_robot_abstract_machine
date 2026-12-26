"""
How any experiment is told: nine parts, always in the same order, with every number
compared with its source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from krrollywood.deck.elements import Paragraph
from krrollywood.deck.slides import BulletSlide
from PIL import Image

from experiment_videos.evidence import NumberCheck
from experiment_videos.exceptions import PartMissing
from experiment_videos.story import Chapter, Story

# %% the parts


class Part(StrEnum):
    """
    What every video tells, in this order.
    """

    QUESTION = "The question"
    WHAT_RAN = "What ran"
    RESULT = "What came out"
    INSIGHTS = "What we learned"
    PROBLEMS = "Problems found"
    NEXT_STEPS = "Possible next steps"
    POTENTIAL = "Potential"
    RECOMMENDATIONS = "Recommendations"
    OWNER_TASKS = "Tasks for you"


# %% one experiment


@dataclass(kw_only=True)
class ExperimentTelling:
    """
    What is said and shown about one experiment.
    """

    identifier: str
    """
    The identifier of the experiment.
    """

    title: str
    """
    The title of the video.
    """

    result_sentence: str
    """
    The result in one sentence.
    """

    chapters: dict[Part, list[Chapter]]
    """
    The chapters of each part.
    """

    number_check: NumberCheck
    """
    Where the numbers come from.
    """

    origin: tuple[str, ...]
    """
    How the video was made and where everything in it comes from, for the last slide.
    """

    owner_tasks: tuple[str, ...] = field(default=())
    """
    What only the owner can do, each with its minutes; empty for nothing.
    """

    def check(self) -> None:
        """
        :raises PartMissing: If a part is left out.
        :raises NumbersWithoutSource: If a number stands in no source.
        """
        for part in Part:
            if not self.chapters.get(part):
                raise PartMissing(part_words=part)
        texts = [self.title, self.result_sentence, *self.owner_tasks, *self.origin]
        for part in Part:
            for chapter in self.chapters[part]:
                texts.extend(chapter.shown_texts)
        self.number_check.check(texts=texts)

    def tell(self) -> Story:
        """
        :return: The story, once every check has passed.
        """
        self.check()
        return Story(
            title=self.title,
            opening_words=self.result_sentence,
            chapters=[chapter for part in Part for chapter in self.chapters[part]],
            credits=BulletSlide(
                title="Where this comes from",
                paragraphs=Paragraph.bullet_points(texts=list(self.origin)),
            ),
        )


# %% the voice


@dataclass(kw_only=True)
class SpokenDifference:
    """
    A line whose voice is given other words than its subtitle.
    """

    written: str
    """
    The subtitle.
    """

    spoken: str
    """
    What the voice is given.
    """

    @classmethod
    def find_all(cls, *, chapters: list[Chapter]) -> list[SpokenDifference]:
        """
        :param chapters: The chapters of a story.
        :return: The lines a reader has to compare.
        """
        return [
            cls(written=line.written, spoken=line.said)
            for chapter in chapters
            for line in chapter.lines
            if line.said != line.written
        ]


def write_review_pictures(*, story: Story, folder: Path) -> None:
    """
    Draws every chapter as the video shows it at its end, for a reader to look at.

    :param story: The story.
    :param folder: Where the pictures go.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for number, chapter in enumerate(story.chapters, start=1):
        video = chapter.make_video()
        frame = video.frame_at(moment=video.duration)
        Image.fromarray(frame.pixels).save(folder / f"chapter_{number:02}.png")
