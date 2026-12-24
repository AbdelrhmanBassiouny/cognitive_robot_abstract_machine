"""
Pictures of what was compared and what was measured, for the video and the slides alike.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from experiment_videos.page import Alignment, Box, Ink, Page

# %% what every figure has


@dataclass(kw_only=True)
class Figure(ABC):
    """
    A picture below a title.
    """

    @abstractmethod
    def draw_on(self, *, page: Page) -> None:
        """
        :param page: An empty page of the size of a figure.
        """

    def draw(self) -> Page:
        """
        :return: The figure on a page of its own.
        """
        page = Page()
        self.draw_on(page=page)
        return page


# %% words


@dataclass(kw_only=True, frozen=True)
class Card:
    """
    A coloured box with a heading and a few short rows.
    """

    heading: str
    """
    The heading.
    """

    rows: tuple[str, ...]
    """
    What is said in it.
    """

    color: str
    """
    The colour of its edge.
    """

    steps: tuple[str, ...] = ()
    """
    What leads to what, drawn as a chain of boxes at the bottom of the card.
    """


@dataclass(kw_only=True)
class CardFigure(Figure):
    """
    Cards beside each other and one sentence below them.
    """

    cards: list[Card]
    """
    The cards.
    """

    footer: str = ""
    """
    The sentence below, empty for none.
    """

    text_size: int = 32
    """
    The size of the letters in the cards.
    """

    gap: int = 28
    """
    The distance between two cards, in pixels.
    """

    def draw_on(self, *, page: Page) -> None:
        width = (page.width - self.gap * (len(self.cards) - 1)) / len(self.cards)
        height = page.height - (100 if self.footer else 10)
        for number, card in enumerate(self.cards):
            box = Box(
                left=number * (width + self.gap), top=0, width=width, height=height
            )
            self.draw_card(page=page, card=card, box=box)
        if self.footer:
            page.write(
                text=self.footer,
                left=page.width / 2,
                top=height + 34,
                size=34,
                is_bold=True,
                alignment=Alignment.CENTER,
            )

    def draw_card(self, *, page: Page, card: Card, box: Box) -> None:
        """
        :param page: The page.
        :param card: A card.
        :param box: Where it goes.
        """
        page.fill(box=box, ink=Ink.PANEL, corner=14)
        page.fill(
            box=Box(left=box.left, top=box.top, width=box.width, height=14),
            ink=card.color,
        )
        inner = Box(
            left=box.left + 28,
            top=box.top + 40,
            width=box.width - 52,
            height=box.height - 50,
        )
        heading_size = max(38, self.text_size + 2)
        chain_height = 74 * len(card.steps)
        top = (
            page.write_rows(
                text=card.heading, box=inner, size=heading_size, is_bold=True
            )
            + 18
        )
        for row in card.rows:
            page.fill(
                box=Box(
                    left=inner.left,
                    top=top + 0.42 * self.text_size,
                    width=10,
                    height=10,
                ),
                ink=card.color,
                corner=5,
            )
            top = (
                page.write_rows(
                    text=row,
                    box=Box(
                        left=inner.left + 26,
                        top=top,
                        width=inner.width - 26,
                        height=inner.bottom - chain_height - top,
                    ),
                    size=self.text_size,
                )
                + 16
            )
        self.draw_chain(
            page=page,
            card=card,
            box=Box(
                left=inner.left,
                top=inner.bottom - chain_height,
                width=inner.width,
                height=chain_height,
            ),
        )

    def draw_chain(self, *, page: Page, card: Card, box: Box) -> None:
        """
        :param page: The page.
        :param card: A card.
        :param box: Where the chain of its steps goes.
        """
        for number, step in enumerate(card.steps):
            top = box.top + number * 74
            page.fill(
                box=Box(left=box.left, top=top, width=box.width, height=50),
                ink=page.ground,
                corner=10,
                outline=card.color,
            )
            page.write(
                text=step,
                left=box.left + box.width / 2,
                top=top + 8,
                size=28,
                alignment=Alignment.CENTER,
                room=box.width - 20,
            )
            if number:
                page.write(
                    text="↓",
                    left=box.left + box.width / 2,
                    top=top - 28,
                    size=26,
                    is_bold=True,
                    alignment=Alignment.CENTER,
                )


# %% counts of endings


@dataclass(kw_only=True, frozen=True)
class EndingCounts:
    """
    How the counted cases ended for one method.
    """

    method_words: str
    """
    The method in plain words.
    """

    solved: int
    """
    How many were solved.
    """

    damaged: int
    """
    In how many something was broken.
    """

    left_open: int
    """
    How many were neither.
    """

    color: str
    """
    The colour of the method.
    """


@dataclass(kw_only=True)
class EndingBars(Figure):
    """
    For each method one bar of all cases: solved, broken, not done.
    """

    counts: list[EndingCounts]
    """
    The methods, in the order shown.
    """

    footer: str
    """
    How many cases there are, and which.
    """

    words_width: int = 560
    """
    How wide the names are, in pixels.
    """

    def draw_on(self, *, page: Page) -> None:
        cases = sum(
            (
                self.counts[0].solved,
                self.counts[0].damaged,
                self.counts[0].left_open,
            )
        )
        scale = (page.width - self.words_width) / cases
        self.draw_legend(page=page)
        pitch = (page.height - 150) / len(self.counts)
        for number, count in enumerate(self.counts):
            top = 76 + number * pitch
            page.fill(box=Box(left=0, top=top, width=10, height=58), ink=count.color)
            page.write(
                text=count.method_words,
                left=26,
                top=top + 13,
                size=30,
                is_bold=number < 3,
                room=self.words_width - 36,
            )
            left = float(self.words_width)
            for amount, ink in (
                (count.solved, Ink.GOOD),
                (count.damaged, Ink.BAD),
                (count.left_open, Ink.HAIRLINE),
            ):
                width = amount * scale
                page.fill(
                    box=Box(left=left, top=top, width=max(width - 3, 1), height=58),
                    ink=ink,
                    corner=4,
                )
                page.write(
                    text=f"{amount}",
                    left=left + width / 2,
                    top=top + 13,
                    size=30,
                    is_bold=True,
                    ink=Ink.TEXT if ink is Ink.HAIRLINE else Ink.PAGE,
                    alignment=Alignment.CENTER,
                    room=width,
                )
                left += width
        page.write(
            text=self.footer, left=0, top=page.height - 40, size=28, ink=Ink.QUIET_TEXT
        )

    def draw_legend(self, *, page: Page) -> None:
        """
        :param page: The page.
        """
        left = float(self.words_width)
        for words, ink in (
            ("solved", Ink.GOOD),
            ("something broken or spilled", Ink.BAD),
            ("not done, nothing broken", Ink.HAIRLINE),
        ):
            page.fill(box=Box(left=left, top=8, width=28, height=28), ink=ink, corner=4)
            page.write(text=words, left=left + 40, top=8, size=28)
            left += 90 + page.measure_text(text=words, size=28)


# %% curves


@dataclass(kw_only=True, frozen=True)
class Curve:
    """
    One method over all costs.
    """

    method_words: str
    """
    The method in plain words.
    """

    values: tuple[float, ...]
    """
    What it reached at each cost.
    """

    color: str
    """
    The colour of the method.
    """

    ranges: tuple[tuple[float, float], ...] = ()
    """
    The likely range at each cost, empty where none is drawn.
    """

    label_shift: float = 0.0
    """
    How far its name is moved down so that names do not overlap, in pixels.
    """


@dataclass(kw_only=True)
class CurveFigure(Figure):
    """
    Curves with their names at the right end.
    """

    curves: list[Curve]
    """
    The curves, the most important one last so that it is on top.
    """

    steps: tuple[str, ...]
    """
    The names of the places along the bottom, evenly spaced.
    """

    bottom_words: str
    """
    What the places along the bottom are.
    """

    side_words: str
    """
    What the height is.
    """

    marks: tuple[int, ...]
    """
    The heights that get a line, from the lowest to the highest.
    """

    footer: str
    """
    What the shade is and how many cases there are.
    """

    def draw_on(self, *, page: Page) -> None:
        plot = Box(left=80, top=60, width=1200, height=540)
        low, high = self.marks[0], self.marks[-1]

        def height_of(value: float) -> float:
            return plot.bottom - (value - low) / (high - low) * plot.height

        def place_of(number: int) -> float:
            return plot.left + 30 + number * (plot.width - 60) / (len(self.steps) - 1)

        page.write(text=self.side_words, left=0, top=6, size=28, ink=Ink.QUIET_TEXT)
        for curve in self.curves:
            if curve.ranges:
                self.draw_shade(
                    page=page,
                    points=[
                        (place_of(number), height_of(item[1]))
                        for number, item in enumerate(curve.ranges)
                    ]
                    + [
                        (place_of(number), height_of(item[0]))
                        for number, item in reversed(list(enumerate(curve.ranges)))
                    ],
                    color=curve.color,
                )
        for mark in self.marks:
            page.drawing.line(
                [(plot.left, height_of(mark)), (plot.right, height_of(mark))],
                fill=Ink.HAIRLINE,
                width=2,
            )
            page.write(
                text=f"{mark}",
                left=plot.left - 14,
                top=height_of(mark) - 15,
                size=26,
                ink=Ink.QUIET_TEXT,
                alignment=Alignment.RIGHT,
            )
        for number, step in enumerate(self.steps):
            page.write(
                text=step,
                left=place_of(number),
                top=plot.bottom + 14,
                size=26,
                ink=Ink.QUIET_TEXT,
                alignment=Alignment.CENTER,
            )
        page.write(
            text=self.bottom_words,
            left=plot.left + plot.width / 2,
            top=plot.bottom + 58,
            size=28,
            ink=Ink.QUIET_TEXT,
            alignment=Alignment.CENTER,
        )
        for curve in self.curves:
            points = [
                (place_of(number), height_of(value))
                for number, value in enumerate(curve.values)
            ]
            page.drawing.line(points, fill=curve.color, width=5, joint="curve")
            for x, y in points:
                page.drawing.ellipse(
                    (x - 8, y - 8, x + 8, y + 8),
                    fill=curve.color,
                    outline=Ink.PAGE,
                    width=2,
                )
            middle = points[-1][1] + curve.label_shift
            page.drawing.line(
                [(points[-1][0] + 14, points[-1][1]), (plot.right + 34, middle)],
                fill=curve.color,
                width=2,
            )
            page.write(
                text=f"{curve.values[-1]:g}  {curve.method_words}",
                left=plot.right + 42,
                top=middle - 16,
                size=28,
                is_bold=True,
            )
        page.write(
            text=self.footer, left=0, top=page.height - 40, size=28, ink=Ink.QUIET_TEXT
        )

    @staticmethod
    def draw_shade(
        *, page: Page, points: list[tuple[float, float]], color: str
    ) -> None:
        """
        :param page: The page.
        :param points: The corners of the shaded part.
        :param color: The colour that is made lighter for it.
        """
        light = "#" + "".join(
            f"{round(255 - (255 - int(color[place : place + 2], 16)) * 0.16):02x}"
            for place in (1, 3, 5)
        )
        page.drawing.polygon(points, fill=light)


# %% leads with their ranges


@dataclass(kw_only=True, frozen=True)
class Lead:
    """
    By how much one method is ahead of another, with the likely range.
    """

    words: str
    """
    Who is compared, and in what.
    """

    points: float
    """
    The lead, in points of 100 cases.
    """

    low: float
    """
    The lower end of the 95 % range.
    """

    high: float
    """
    The upper end.
    """

    color: str
    """
    The colour of the method that is ahead or behind.
    """


@dataclass(kw_only=True)
class LeadFigure(Figure):
    """
    Leads and their ranges beside a line at zero.
    """

    leads: list[Lead]
    """
    The leads, from top to bottom.
    """

    marks: tuple[int, ...]
    """
    The leads that get a line.
    """

    footer: str
    """
    What the bars are.
    """

    words_width: int = 850
    """
    How wide the words are, in pixels.
    """

    def draw_on(self, *, page: Page) -> None:
        plot = Box(
            left=self.words_width + 40, top=56, width=640, height=page.height - 170
        )
        low, high = self.marks[0], self.marks[-1]

        def place_of(value: float) -> float:
            return plot.left + (value - low) / (high - low) * plot.width

        page.write(
            text="behind",
            left=place_of(0) - 16,
            top=8,
            size=28,
            ink=Ink.QUIET_TEXT,
            alignment=Alignment.RIGHT,
        )
        page.write(
            text="ahead", left=place_of(0) + 16, top=8, size=28, ink=Ink.QUIET_TEXT
        )
        for mark in self.marks:
            page.drawing.line(
                [(place_of(mark), plot.top), (place_of(mark), plot.bottom)],
                fill=Ink.TEXT if mark == 0 else Ink.HAIRLINE,
                width=3 if mark == 0 else 2,
            )
            page.write(
                text=f"{mark}",
                left=place_of(mark),
                top=plot.bottom + 10,
                size=26,
                ink=Ink.QUIET_TEXT,
                alignment=Alignment.CENTER,
            )
        pitch = plot.height / len(self.leads)
        for number, lead in enumerate(self.leads):
            middle = plot.top + (number + 0.5) * pitch
            page.write(
                text=lead.words,
                left=0,
                top=middle - 16,
                size=29,
                room=self.words_width,
            )
            page.drawing.line(
                [(place_of(lead.low), middle), (place_of(lead.high), middle)],
                fill=lead.color,
                width=7,
            )
            x = place_of(lead.points)
            page.drawing.ellipse(
                (x - 13, middle - 13, x + 13, middle + 13),
                fill=lead.color,
                outline=Ink.PAGE,
                width=3,
            )
            page.write(
                text=f"{lead.points:.1f}  ({lead.low:.1f} to {lead.high:.1f})",
                left=page.width,
                top=middle - 16,
                size=28,
                is_bold=True,
                alignment=Alignment.RIGHT,
            )
        page.write(
            text=self.footer, left=0, top=page.height - 40, size=28, ink=Ink.QUIET_TEXT
        )
