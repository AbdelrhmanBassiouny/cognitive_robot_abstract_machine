"""
What pictures are drawn on: a page that refuses text that does not fit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from experiment_videos.exceptions import TextDoesNotFit

# %% colours and letters


class Ink(StrEnum):
    """
    The colours everything but the pictures of the robot is drawn in.
    """

    PAGE = "#ffffff"
    PANEL = "#f4f5f7"
    HAIRLINE = "#d5d9e0"
    TEXT = "#191919"
    QUIET_TEXT = "#595f69"
    GOOD = "#0b7a2f"
    BAD = "#c02f30"
    UNDECIDED = "#8a909b"


class Alignment(StrEnum):
    """
    Which part of a line stands at the place given, as Pillow names it.
    """

    LEFT = "la"
    CENTER = "ma"
    RIGHT = "ra"


@dataclass(kw_only=True, frozen=True)
class Lettering:
    """
    The font everything is written in.
    """

    folder: Path = Path("/usr/share/fonts/opentype/inter")
    """
    The folder of its files.
    """

    regular: str = "Inter-Regular.otf"
    """
    The file of the normal letters.
    """

    bold: str = "Inter-Bold.otf"
    """
    The file of the bold letters.
    """

    @cache
    def load_font(self, *, size: int, is_bold: bool) -> ImageFont.FreeTypeFont:
        """
        :param size: The size in pixels.
        :param is_bold: Whether the letters are bold.
        :return: The font.
        """
        name = self.bold if is_bold else self.regular
        return ImageFont.truetype(str(self.folder / name), size)


# %% places


@dataclass(kw_only=True, frozen=True)
class Box:
    """
    A part of a page, in pixels.
    """

    left: float
    """
    Its left side.
    """

    top: float
    """
    Its top.
    """

    width: float
    """
    How wide it is.
    """

    height: float
    """
    How high it is.
    """

    @property
    def right(self) -> float:
        """
        :return: Its right side.
        """
        return self.left + self.width

    @property
    def bottom(self) -> float:
        """
        :return: Its bottom.
        """
        return self.top + self.height

    @property
    def corners(self) -> tuple[float, float, float, float]:
        """
        :return: Left, top, right and bottom.
        """
        return (self.left, self.top, self.right, self.bottom)


# %% the page


@dataclass(kw_only=True)
class Page:
    """
    A picture that is being drawn, and every text written on it.
    """

    width: int = 1800
    """
    How wide it is, in pixels.
    """

    height: int = 780
    """
    How high it is, in pixels.
    """

    ground: str = Ink.PAGE
    """
    The colour it starts with.
    """

    lettering: Lettering = field(default_factory=Lettering)
    """
    The font.
    """

    smallest_size: int = 24
    """
    The smallest letters a viewer can read, in pixels; smaller ones are refused.
    """

    texts: list[str] = field(init=False, default_factory=list)
    """
    Everything written, in order.
    """

    image: Image.Image = field(init=False)
    """
    The picture.
    """

    drawing: ImageDraw.ImageDraw = field(init=False)
    """
    What draws on it.
    """

    def __post_init__(self) -> None:
        self.image = Image.new("RGB", (self.width, self.height), self.ground)
        self.drawing = ImageDraw.Draw(self.image)

    @property
    def pixels(self) -> np.ndarray:
        """
        :return: The picture as rows of red, green and blue.
        """
        return np.asarray(self.image)

    # %% text

    def measure_text(self, *, text: str, size: int, is_bold: bool = False) -> float:
        """
        :param text: One line.
        :param size: The size of the letters.
        :param is_bold: Whether they are bold.
        :return: How wide the line is.
        """
        return self.lettering.load_font(size=size, is_bold=is_bold).getlength(text)

    def write(
        self,
        *,
        text: str,
        left: float,
        top: float,
        size: int = 28,
        is_bold: bool = False,
        ink: str = Ink.TEXT,
        alignment: Alignment = Alignment.LEFT,
        room: float | None = None,
    ) -> None:
        """
        Writes one line.

        :param text: The line.
        :param left: Where the part of it that ``alignment`` names stands.
        :param top: The top of its letters.
        :param size: The size of the letters.
        :param is_bold: Whether they are bold.
        :param ink: Their colour.
        :param alignment: Which part of the line stands at ``left``.
        :param room: How wide it may be, None for the whole page.
        :raises TextDoesNotFit: If it is wider, leaves the page or is too small to read.
        """
        width = self.measure_text(text=text, size=size, is_bold=is_bold)
        share = {Alignment.LEFT: 0.0, Alignment.CENTER: 0.5, Alignment.RIGHT: 1.0}
        start = left - share[alignment] * width
        is_on_page = (
            start >= 0 and start + width <= self.width and top + size <= self.height
        )
        is_in_room = room is None or width <= room
        if not (is_on_page and is_in_room and size >= self.smallest_size):
            raise TextDoesNotFit(text=text, room=f"{room or self.width} pixels")
        self.drawing.text(
            (left, top),
            text,
            font=self.lettering.load_font(size=size, is_bold=is_bold),
            fill=ink,
            anchor=alignment,
        )
        self.texts.append(text)

    def break_into_rows(
        self, *, text: str, size: int, width: float, is_bold: bool = False
    ) -> list[str]:
        """
        :param text: A text.
        :param size: The size of the letters.
        :param width: How wide a row may be.
        :param is_bold: Whether the letters are bold.
        :return: The rows it takes.
        """
        rows = [""]
        for word in text.split():
            longer = f"{rows[-1]} {word}".strip()
            if self.measure_text(text=longer, size=size, is_bold=is_bold) <= width:
                rows[-1] = longer
            else:
                rows.append(word)
        return rows

    def write_rows(
        self,
        *,
        text: str,
        box: Box,
        size: int = 28,
        is_bold: bool = False,
        ink: str = Ink.TEXT,
        row_pitch: float = 1.28,
    ) -> float:
        """
        Writes a text on as many rows as it needs.

        :param text: The text.
        :param box: The room for it.
        :param size: The size of the letters.
        :param is_bold: Whether they are bold.
        :param ink: Their colour.
        :param row_pitch: The distance between rows, in sizes.
        :return: Where the next row would start.
        :raises TextDoesNotFit: If the rows need more room than there is.
        """
        rows = self.break_into_rows(
            text=text, size=size, width=box.width, is_bold=is_bold
        )
        if len(rows) * size * row_pitch > box.height + 0.3 * size:
            raise TextDoesNotFit(text=text, room=f"{box.width} x {box.height} pixels")
        top = box.top
        for row in rows:
            self.write(
                text=row,
                left=box.left,
                top=top,
                size=size,
                is_bold=is_bold,
                ink=ink,
                room=box.width,
            )
            top += size * row_pitch
        return top

    # %% shapes

    def fill(
        self, *, box: Box, ink: str, corner: float = 0, outline: str | None = None
    ) -> None:
        """
        :param box: What to fill.
        :param ink: The colour.
        :param corner: How round the corners are, in pixels.
        :param outline: The colour of its edge, None for none.
        """
        self.drawing.rounded_rectangle(
            box.corners, radius=corner, fill=ink, outline=outline, width=2
        )

    def paste(self, *, picture: np.ndarray, left: int, top: int) -> None:
        """
        :param picture: Rows of red, green and blue.
        :param left: Where its left side goes.
        :param top: Where its top goes.
        """
        self.image.paste(Image.fromarray(picture), (left, top))
