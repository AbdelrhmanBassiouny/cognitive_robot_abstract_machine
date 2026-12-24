"""
Recorded runs as moving pictures: beside the robot what it does, why, what its sensors
say and how it ended.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import numpy as np
from krrollywood.slides import HeldSlide
from krrood_image.image import ColorImage
from PIL import Image

from experiment_videos.page import Alignment, Box, Ink, Page
from experiment_videos.recording import RunRecording
from experiment_videos.scene_choice import Ending

# %% what a panel tells


@dataclass(kw_only=True, frozen=True)
class PanelNote:
    """
    What the robot does from one moment on, and why.
    """

    second: float
    """
    From when on, in seconds of the run.
    """

    action_words: str
    """
    What it does.
    """

    reason_words: str
    """
    The rule, note or test behind it.
    """


@dataclass(kw_only=True, frozen=True)
class SensorDisplay:
    """
    A recorded signal the viewer sees.
    """

    reading_name: str
    """
    The name of the signal in the recording.
    """

    words: str
    """
    What it is.
    """

    unit: str
    """
    Its unit.
    """

    def tell_value(self, *, recording: RunRecording, second: float) -> str:
        """
        :param recording: A run.
        :param second: A moment of it.
        :return: The value then, in words.
        """
        values = recording.readings[self.reading_name]
        value = values[recording.index_at(second=second)]
        return f"{self.words}: {value:.0f} {self.unit}"


@dataclass(kw_only=True, frozen=True)
class RunEnding:
    """
    How a run ended, for the viewer.
    """

    second: float
    """
    When it was decided, in seconds of the run.
    """

    ending: Ending
    """
    How it was counted.
    """

    words: str
    """
    What happened.
    """


# %% the pictures of a run


@dataclass(kw_only=True)
class PictureSource(ABC):
    """
    Draws the robot at the samples of a recording and keeps the pictures in a folder.
    """

    recording: RunRecording
    """
    The run.
    """

    folder: Path
    """
    Where the pictures are kept.
    """

    quality: int = 94
    """
    How well a kept picture is saved, out of 100.
    """

    @abstractmethod
    def draw_sample(self, *, index: int) -> np.ndarray:
        """
        :param index: The number of a sample of the recording.
        :return: The picture of the robot then.
        """

    def picture_at(self, *, second: float) -> np.ndarray:
        """
        :param second: A moment of the run.
        :return: The picture of the robot then.
        """
        index = self.recording.index_at(second=second)
        path = self.folder / f"{index:06}.jpg"
        if not path.exists():
            self.folder.mkdir(parents=True, exist_ok=True)
            Image.fromarray(self.draw_sample(index=index)).save(
                path, quality=self.quality, subsampling=0
            )
        return np.asarray(Image.open(path))


# %% one run beside its picture


@dataclass(kw_only=True)
class RunPanel:
    """
    One run as the viewer sees it.
    """

    title: str
    """
    The name of the method in plain words.
    """

    knowledge: str
    """
    What the method gets to know.
    """

    color: str
    """
    The colour of the method, the same in every picture.
    """

    pictures: PictureSource
    """
    The pictures of the robot.
    """

    notes: list[PanelNote]
    """
    What it does and why, in order.
    """

    sensors: list[SensorDisplay]
    """
    The signals shown; the first one is also drawn as a curve.
    """

    ending: RunEnding
    """
    How it ended.
    """

    start: float
    """
    From when on the run is shown, in seconds of the run.
    """

    end: float
    """
    Until when it is shown; the last picture then stays.
    """

    @property
    def recording(self) -> RunRecording:
        """
        :return: The run.
        """
        return self.pictures.recording

    def note_at(self, *, second: float) -> PanelNote:
        """
        :param second: A moment of the run.
        :return: What it does then.
        """
        return [
            note
            for note in self.notes
            if note.second <= second or note is self.notes[0]
        ][-1]

    # %% drawing

    def draw_header(self, *, page: Page, box: Box) -> None:
        """
        :param page: The page.
        :param box: Where the name of the method goes.
        """
        page.fill(
            box=Box(left=box.left, top=box.top, width=10, height=box.height),
            ink=self.color,
        )
        room = box.width - 24
        page.write(
            text=self.title,
            left=box.left + 24,
            top=box.top + 2,
            size=32,
            is_bold=True,
            room=room,
        )
        page.write(
            text=self.knowledge,
            left=box.left + 24,
            top=box.top + 44,
            size=25,
            ink=Ink.QUIET_TEXT,
            room=room,
        )

    def draw_ending(self, *, page: Page, box: Box) -> None:
        """
        :param page: The page.
        :param box: The bottom of the picture of the robot.
        """
        ink = {
            Ending.SOLVED: Ink.GOOD,
            Ending.DAMAGED: Ink.BAD,
            Ending.OPEN: Ink.UNDECIDED,
        }[self.ending.ending]
        page.fill(box=box, ink=ink)
        page.write(
            text=self.ending.words,
            left=box.left + box.width / 2,
            top=box.top + 10,
            size=28,
            is_bold=True,
            ink=Ink.PAGE,
            alignment=Alignment.CENTER,
            room=box.width - 20,
        )

    def draw_text(self, *, page: Page, box: Box, second: float, size: int = 26) -> None:
        """
        :param page: The page.
        :param box: Where what it does, why and the sensors go.
        :param second: The moment of the run.
        :param size: The size of the letters.
        """
        note = self.note_at(second=second)
        sensor_height = 72
        top = page.write_rows(
            text=note.action_words,
            box=Box(left=box.left, top=box.top, width=box.width, height=4 * size),
            size=size,
            is_bold=True,
        )
        page.write_rows(
            text=f"Why: {note.reason_words}",
            box=Box(
                left=box.left,
                top=top + 4,
                width=box.width,
                height=box.bottom - sensor_height - 8 - top,
            ),
            size=size,
        )
        self.draw_sensors(
            page=page,
            box=Box(
                left=box.left,
                top=box.bottom - sensor_height,
                width=box.width,
                height=sensor_height,
            ),
            second=second,
        )

    def draw_sensors(self, *, page: Page, box: Box, second: float) -> None:
        """
        :param page: The page.
        :param box: Where the values and the curve go.
        :param second: The moment of the run.
        """
        page.fill(box=box, ink=Ink.PANEL, corner=8)
        words_width = 330
        for row, sensor in enumerate(self.sensors):
            page.write(
                text=sensor.tell_value(recording=self.recording, second=second),
                left=box.left + 12,
                top=box.top + 7 + 32 * row,
                size=24,
                room=words_width,
            )
        self.draw_curve(
            page=page,
            box=Box(
                left=box.left + words_width + 24,
                top=box.top + 8,
                width=box.width - words_width - 36,
                height=box.height - 16,
            ),
            second=second,
        )

    def draw_curve(self, *, page: Page, box: Box, second: float) -> None:
        """
        Draws the first signal from the start until now.

        :param page: The page.
        :param box: The room for the whole run.
        :param second: The moment of the run.
        """
        first, last = (
            self.recording.index_at(second=moment) for moment in (self.start, self.end)
        )
        now = self.recording.index_at(second=min(second, self.end))
        values = np.array(self.recording.readings[self.sensors[0].reading_name])
        highest = max(float(values[first : last + 1].max()), 1.0)
        times = (np.arange(first, now + 1) - first) / max(last - first, 1)
        points = [
            (box.left + x * box.width, box.bottom - y / highest * box.height)
            for x, y in zip(times, values[first : now + 1])
        ]
        page.drawing.line(
            [(box.left, box.bottom), (box.right, box.bottom)],
            fill=Ink.HAIRLINE,
            width=2,
        )
        if len(points) > 1:
            page.drawing.line(points, fill=self.color, width=3)


# %% runs as moving pictures


@dataclass(kw_only=True)
class RunFilm(HeldSlide, ABC):
    """
    Runs played together on one page, all from their start; the last picture stays until
    the film ends.
    """

    title: str
    """
    What is seen.
    """

    subtitle: str
    """
    Why this case is shown and what is wrong in it.
    """

    panels: list[RunPanel]
    """
    The runs.
    """

    speed: float
    """
    How many seconds of the run pass in one second of film.
    """

    held_for: timedelta = timedelta(0)
    """
    How long it is held; longer than :attr:`playing_time` where more is said over it.
    """

    held_after_end: float = 3.0
    """
    How many seconds the last picture stays at least.
    """

    last_frame: Page | None = field(init=False, default=None)
    """
    The page once every run has ended, drawn once.
    """

    def __post_init__(self) -> None:
        shortest = timedelta(seconds=self.playing_time + self.held_after_end)
        self.held_for = max(self.held_for, shortest)

    @property
    def playing_time(self) -> float:
        """
        :return: How many seconds of film pass until every run has ended.
        """
        return max(panel.end - panel.start for panel in self.panels) / self.speed

    @property
    def speed_words(self) -> str:
        """
        :return: The speed, for the viewer.
        """
        if self.speed == 1:
            return "Real speed"
        return f"Shown {self.speed:g} times faster"

    @abstractmethod
    def draw_body(self, *, page: Page, elapsed: float) -> None:
        """
        :param page: The page, as large as a figure.
        :param elapsed: How many seconds of the runs have passed.
        """

    def draw_page(self, *, second: float) -> Page:
        """
        :param second: A second of the film.
        :return: What the film shows then, without title.
        """
        page = Page()
        self.draw_body(page=page, elapsed=second * self.speed)
        return page

    def draw_frame(self, *, second: float) -> Page:
        """
        :param second: A second of the film.
        :return: The whole frame.
        """
        is_over = second >= self.playing_time
        if is_over and self.last_frame is not None:
            return self.last_frame
        frame = StagePage.compose(
            title=self.title,
            subtitle=self.subtitle,
            badge=self.speed_words,
            body=self.draw_page(second=second),
        )
        if is_over:
            self.last_frame = frame
        return frame

    def frame_at(self, *, moment: timedelta) -> ColorImage:
        return ColorImage(
            pixels=self.draw_frame(second=moment.total_seconds()).pixels.copy()
        )

    def draw_pictures(self, *, frames_per_second: int) -> None:
        """
        Draws every picture of the robot the film needs, so that it plays without
        waiting.

        :param frames_per_second: How many frames one second of the film has.
        """
        for number in range(int(self.playing_time * frames_per_second) + 2):
            elapsed = number / frames_per_second * self.speed
            for panel in self.panels:
                panel.pictures.picture_at(second=min(panel.start + elapsed, panel.end))


@dataclass(kw_only=True)
class SideBySideFilm(RunFilm):
    """
    Up to three runs of the same case beside each other.
    """

    picture_height: int = 384
    """
    How high a picture of the robot is, in pixels.
    """

    panel_width: int = 584
    """
    How wide a run is, in pixels.
    """

    gap: int = 24
    """
    The distance between two runs, in pixels.
    """

    def draw_body(self, *, page: Page, elapsed: float) -> None:
        header, ending = 84, 50
        for number, panel in enumerate(self.panels):
            left = number * (self.panel_width + self.gap)
            second = min(panel.start + elapsed, panel.end)
            panel.draw_header(
                page=page, box=Box(left=left, top=0, width=self.panel_width, height=76)
            )
            page.paste(
                picture=panel.pictures.picture_at(second=second), left=left, top=header
            )
            bottom = header + self.picture_height
            if second >= panel.ending.second:
                panel.draw_ending(
                    page=page,
                    box=Box(
                        left=left,
                        top=bottom - ending,
                        width=self.panel_width - 1,
                        height=ending - 1,
                    ),
                )
            panel.draw_text(
                page=page,
                box=Box(
                    left=left,
                    top=bottom + 12,
                    width=self.panel_width,
                    height=page.height - bottom - 12,
                ),
                second=second,
            )


@dataclass(kw_only=True)
class CloseFilm(RunFilm):
    """
    One run with a large picture.
    """

    picture_width: int = 1200
    """
    How wide the picture of the robot is, in pixels.
    """

    def draw_body(self, *, page: Page, elapsed: float) -> None:
        panel = self.panels[0]
        second = min(panel.start + elapsed, panel.end)
        page.paste(picture=panel.pictures.picture_at(second=second), left=0, top=0)
        if second >= panel.ending.second:
            panel.draw_ending(
                page=page,
                box=Box(
                    left=0,
                    top=page.height - 52,
                    width=self.picture_width - 1,
                    height=51,
                ),
            )
        left = self.picture_width + 36
        width = page.width - left
        panel.draw_header(page=page, box=Box(left=left, top=0, width=width, height=76))
        panel.draw_text(
            page=page,
            box=Box(left=left, top=116, width=width, height=page.height - 116),
            second=second,
            size=32,
        )


# %% a page with its title


@dataclass(kw_only=True)
class StagePage(Page):
    """
    A whole frame of the video: a title, what it says below it, and a figure.

    The bottom stays free for the subtitles.
    """

    width: int = 1920
    height: int = 1080

    margin: int = 60
    """
    The free space at both sides, in pixels.
    """

    @classmethod
    def compose(cls, *, title: str, subtitle: str, body: Page, badge: str = "") -> Page:
        """
        :param title: The title.
        :param subtitle: A line below it.
        :param body: The figure.
        :param badge: A short remark at the right, such as the speed; empty for none.
        :return: The frame.
        """
        frame = cls()
        right = frame.width - frame.margin
        badge_width = 0.0
        if badge:
            badge_width = frame.measure_text(text=badge, size=28, is_bold=True) + 40
            frame.fill(
                box=Box(left=right - badge_width, top=30, width=badge_width, height=50),
                ink=Ink.TEXT,
                corner=25,
            )
            frame.write(
                text=badge,
                left=right - 20,
                top=40,
                size=28,
                is_bold=True,
                ink=Ink.PAGE,
                alignment=Alignment.RIGHT,
            )
        frame.write(
            text=title,
            left=frame.margin,
            top=26,
            size=46,
            is_bold=True,
            room=right - frame.margin - badge_width - 20,
        )
        frame.write(
            text=subtitle,
            left=frame.margin,
            top=89,
            size=26,
            ink=Ink.QUIET_TEXT,
            room=right - frame.margin,
        )
        frame.image.paste(body.image, (frame.margin, 142))
        frame.texts += body.texts
        return frame
