"""
Pictures that move: footage of a run beside what happens in it, and a search that
reaches one situation after the other.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import timedelta
from enum import StrEnum

import numpy as np
from krrollywood.encoding import VideoFile
from krrollywood.slides import HeldSlide
from krrood_image.image import ColorImage
from PIL import Image

from experiment_videos.film import StagePage
from experiment_videos.page import Alignment, Box, Ink, Page
from experiment_videos.search_trace import SearchedState, SearchTrace

# %% what every moving picture has


@dataclass(kw_only=True)
class MovingFigure(HeldSlide, ABC):
    """
    A figure that changes while it is shown; its last picture stays.
    """

    title: str
    """
    What is seen.
    """

    subtitle: str
    """
    How it was chosen.
    """

    badge: str
    """
    A short remark at the right, such as the speed.
    """

    held_for: timedelta = timedelta(0)
    """
    How long it is held; at least until it has finished moving.
    """

    held_after_end: float = 2.0
    """
    How many seconds the last picture stays at least.
    """

    def __post_init__(self) -> None:
        shortest = timedelta(seconds=self.playing_time + self.held_after_end)
        self.held_for = max(self.held_for, shortest)

    @property
    @abstractmethod
    def playing_time(self) -> float:
        """
        :return: How many seconds it moves.
        """

    @property
    @abstractmethod
    def shown_texts(self) -> list[str]:
        """
        :return: Everything that is written in it at some time.
        """

    @abstractmethod
    def draw_body(self, *, second: float) -> Page:
        """
        :param second: A second of the film.
        :return: What it shows then, without title.
        """

    def frame_at(self, *, moment: timedelta) -> ColorImage:
        second = min(moment.total_seconds(), self.playing_time)
        frame = StagePage.compose(
            title=self.title,
            subtitle=self.subtitle,
            badge=self.badge,
            body=self.draw_body(second=second),
        )
        return ColorImage(pixels=frame.pixels.copy())


# %% footage


@dataclass(kw_only=True, frozen=True)
class FootageNote:
    """
    What happens in the footage from one moment on.
    """

    second: float
    """
    From when on, in seconds of the recording.
    """

    words: str
    """
    What happens.
    """


@dataclass(kw_only=True)
class FootageFilm(MovingFigure):
    """
    A recorded video of a run with the list of its steps beside it.
    """

    footage: VideoFile
    """
    The recorded video.
    """

    notes: list[FootageNote]
    """
    The steps, in order.
    """

    footer: str
    """
    What the viewer has to know about the footage.
    """

    speed: float
    """
    How many seconds of the recording pass in one second of film.
    """

    picture_width: int = 1040
    """
    How wide the footage is drawn, in pixels.
    """

    @property
    def playing_time(self) -> float:
        return self.footage.duration.total_seconds() / self.speed

    @property
    def shown_texts(self) -> list[str]:
        return [self.footer, *(note.words for note in self.notes)]

    def draw_body(self, *, second: float) -> Page:
        page = Page()
        # the last frame of a file cannot always be read, so stop just before it
        last = self.footage.duration.total_seconds() - 0.2
        recorded = min(second * self.speed, last)
        picture = self.footage.frame_at(moment=timedelta(seconds=recorded)).pixels
        height = round(self.picture_width * picture.shape[0] / picture.shape[1])
        scaled = Image.fromarray(picture).resize((self.picture_width, height))
        page.paste(picture=np.asarray(scaled), left=0, top=0)
        left = self.picture_width + 50
        self.draw_notes(page=page, left=left, recorded=recorded)
        page.write_rows(
            text=self.footer,
            box=Box(
                left=left, top=page.height - 150, width=page.width - left, height=150
            ),
            size=28,
            ink=Ink.QUIET_TEXT,
        )
        return page

    def draw_notes(self, *, page: Page, left: float, recorded: float) -> None:
        """
        :param page: The page.
        :param left: Where the steps start.
        :param recorded: The moment of the recording that is shown.
        """
        begun = [note for note in self.notes if note.second <= recorded]
        top = 6.0
        for note in self.notes:
            is_now = bool(begun) and note is begun[-1]
            top = (
                page.write_rows(
                    text=note.words,
                    box=Box(left=left, top=top, width=page.width - left, height=130),
                    size=34,
                    is_bold=is_now,
                    ink=Ink.TEXT if note in begun else Ink.UNDECIDED,
                )
                + 16
            )


# %% a search


class SceneInk(StrEnum):
    """
    The colours of what is in the rooms.
    """

    FIRST_BOX = "#c25a00"
    SECOND_BOX = "#2f5fb3"
    ROBOT = "#191919"
    ROOM = "#ffffff"


@dataclass(kw_only=True)
class SearchFilm(MovingFigure):
    """
    The situations a search reaches, each drawn as two rooms, one after the other until
    the goal is reached.
    """

    trace: SearchTrace
    """
    What the search did.
    """

    room_words: tuple[str, str]
    """
    The names of the two rooms.
    """

    seconds_per_state: float = 2.0
    """
    How long it takes until the next situation appears.
    """

    card: Box = field(default_factory=lambda: Box(left=0, top=0, width=316, height=176))
    """
    The size of one drawn situation.
    """

    head_height: int = 60
    """
    The height of the row that says how many steps were taken, in pixels.
    """

    @property
    def playing_time(self) -> float:
        # the plan is marked once the goal has been seen
        return (self.trace.goal_number + 2) * self.seconds_per_state

    @property
    def shown_texts(self) -> list[str]:
        return [*self.room_words, "start", "goal"]

    @property
    def places(self) -> list[Box]:
        """
        :return: Where each situation up to the goal is drawn.
        """
        states = self.trace.states[: self.trace.goal_number + 1]
        columns = states[-1].steps + 1
        pitch = (Page().width - self.card.width) / (columns - 1)
        room = Page().height - self.head_height
        places = []
        for number, state in enumerate(states):
            same_column = [
                other for other, item in enumerate(states) if item.steps == state.steps
            ]
            row = same_column.index(number)
            row_height = room / len(same_column)
            places.append(
                Box(
                    left=state.steps * pitch,
                    top=self.head_height
                    + (row + 0.5) * row_height
                    - self.card.height / 2,
                    width=self.card.width,
                    height=self.card.height,
                )
            )
        return places

    def draw_body(self, *, second: float) -> Page:
        page = Page()
        shown = min(int(second / self.seconds_per_state), self.trace.goal_number)
        is_solved = second >= (self.trace.goal_number + 1) * self.seconds_per_state
        places = self.places
        on_the_way = set(self.trace.plan_numbers)
        for number, place in enumerate(places[: shown + 1]):
            state = self.trace.states[number]
            is_marked = is_solved and number in on_the_way
            page.write(
                text="start"
                if state.steps == 0
                else f"{state.steps} " + ("step" if state.steps == 1 else "steps"),
                left=place.left + place.width / 2,
                top=6,
                size=30,
                ink=Ink.QUIET_TEXT,
                alignment=Alignment.CENTER,
            )
            if state.previous is not None:
                before = places[state.previous]
                page.drawing.line(
                    [
                        (before.right, before.top + before.height / 2),
                        (place.left, place.top + place.height / 2),
                    ],
                    fill=Ink.GOOD if is_marked else Ink.UNDECIDED,
                    width=8 if is_marked else 3,
                )
        for number, place in enumerate(places[: shown + 1]):
            is_marked = is_solved and number in on_the_way
            self.draw_state(
                page=page,
                place=place,
                state=self.trace.states[number],
                is_marked=is_marked or self.trace.states[number].reaches_goal,
            )
        return page

    def draw_state(
        self, *, page: Page, place: Box, state: SearchedState, is_marked: bool
    ) -> None:
        """
        :param page: The page.
        :param place: Where it goes.
        :param state: The situation.
        :param is_marked: Whether it is on the way to the goal.
        """
        page.fill(
            box=place,
            ink=Ink.PANEL,
            corner=12,
            outline=Ink.GOOD if is_marked else Ink.HAIRLINE,
        )
        if is_marked:
            page.drawing.rounded_rectangle(
                place.corners, radius=12, outline=Ink.GOOD, width=7
            )
        room_width = (place.width - 36) / 2
        for room, words in enumerate(self.room_words):
            left = place.left + 12 + room * (room_width + 12)
            page.fill(
                box=Box(left=left, top=place.top + 46, width=room_width, height=118),
                ink=SceneInk.ROOM,
                corner=6,
                outline=Ink.HAIRLINE,
            )
            page.write(
                text=words,
                left=left + room_width / 2,
                top=place.top + 14,
                size=24,
                ink=Ink.QUIET_TEXT,
                alignment=Alignment.CENTER,
            )
            self.draw_room(
                page=page, state=state, room=room, left=left, floor=place.top + 158
            )

    def draw_room(
        self, *, page: Page, state: SearchedState, room: int, left: float, floor: float
    ) -> None:
        """
        :param page: The page.
        :param state: The situation.
        :param room: The number of a room.
        :param left: Its left side.
        :param floor: The height of its floor.
        """
        carried = [box for box, place in enumerate(state.box_rooms) if place == -1]
        for box, place in enumerate(state.box_rooms):
            if place == room:
                self.draw_box(
                    page=page, box=box, left=left + 62 + box * 37, bottom=floor
                )
        if state.robot_room != room:
            return
        page.fill(
            box=Box(left=left + 8, top=floor - 34, width=46, height=26),
            ink=SceneInk.ROBOT,
            corner=5,
        )
        for wheel in (left + 12, left + 38):
            page.drawing.ellipse(
                (wheel, floor - 12, wheel + 12, floor), fill=SceneInk.ROBOT
            )
        for number, box in enumerate(carried):
            self.draw_box(
                page=page, box=box, left=left + 14, bottom=floor - 36 - number * 36
            )

    @staticmethod
    def draw_box(*, page: Page, box: int, left: float, bottom: float) -> None:
        """
        :param page: The page.
        :param box: The number of a box.
        :param left: Its left side.
        :param bottom: Its lower side.
        """
        ink = (SceneInk.FIRST_BOX, SceneInk.SECOND_BOX)[box]
        page.fill(
            box=Box(left=left, top=bottom - 34, width=34, height=34), ink=ink, corner=4
        )
        page.write(
            text="AB"[box],
            left=left + 17,
            top=bottom - 32,
            size=26,
            is_bold=True,
            ink=Ink.PAGE,
            alignment=Alignment.CENTER,
        )
