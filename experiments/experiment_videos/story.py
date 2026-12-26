"""
A story told once that becomes both a narrated video and a deck of slides.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from datetime import timedelta
from pathlib import Path

from krrollywood.captions import CaptionStyle
from krrollywood.deck.components import TakeAway
from krrollywood.deck.deck import Deck, PageDecoration
from krrollywood.deck.elements import Element, Paragraph, Picture, TextFrame
from krrollywood.deck.geometry import Position, Rectangle, Size
from krrollywood.deck.pdf import PDFRenderer
from krrollywood.deck.power_point import PowerPointRenderer
from krrollywood.deck.slides import ContentSlide, PlainSlide, Slide
from krrollywood.deck.style import DeckTheme, PredefinedDeckTheme
from krrollywood.encoding import EncoderPreset, H264Encoder, VideoFile
from krrollywood.frame import Resolution
from krrollywood.narration import NarratedLine, NarratedScene, Storyboard
from krrollywood.overlays import ProgressBar
from krrollywood.production import VideoProduction
from krrollywood.shading import EvenShade, Shade
from krrollywood.slides import HeldSlide, SingleFrameSlide
from krrollywood.theme import PredefinedVideoTheme
from krrollywood.timeline import TimelineStyle, Transition
from krrood_image.color import Color
from krrood.units import BitRate, DataSize
from krrood_image.image import ColorImage
from typing_extensions import Sequence

from experiment_videos.exceptions import VideoOutOfBounds
from experiment_videos.figures import Figure
from experiment_videos.film import RunFilm, StagePage
from experiment_videos.moving import MovingFigure
from experiment_videos.page import Alignment, Ink, Page

# %% subtitles


@dataclass(kw_only=True)
class LargeCaption(CaptionStyle):
    """
    Subtitles large enough for a full high definition frame, in the free band at its
    bottom.
    """

    shade: Shade = EvenShade(darkness=0.0)
    """
    None, as the band is always empty.
    """

    row_pitch: int = 50
    size: int = 40
    """
    The size of the letters, in pixels.
    """

    def captioned(self, *, frame: ColorImage, rows: Sequence[str]) -> ColorImage:
        resolution = Resolution.from_image(image=frame)
        page = Page(width=resolution.width, height=resolution.height)
        page.paste(picture=frame.pixels, left=0, top=0)
        for number, row in enumerate(rows):
            page.write(
                text=row,
                left=resolution.width / 2,
                top=resolution.stage_height + 28 + number * self.row_pitch,
                size=self.size,
                ink=Ink.TEXT,
                alignment=Alignment.CENTER,
            )
        return ColorImage(pixels=page.pixels.copy())


# %% the look of the slides


@dataclass(kw_only=True)
class PageDecorationWithoutLogo(PageDecoration):
    """
    The title bar and the footer of a slide, without the logo of any institution.
    """

    def elements(
        self,
        *,
        slide: Slide,
        page_number: int,
        sections: list[str],
        page_size: Size,
        theme: DeckTheme,
    ) -> list[Element]:
        """
        As :meth:`PageDecoration.elements`, without the logo.
        """
        decoration = super().elements(
            slide=slide,
            page_number=page_number,
            sections=sections,
            page_size=page_size,
            theme=theme,
        )
        return [item for item in decoration if not isinstance(item, Picture)]


# %% chapters


@dataclass(kw_only=True)
class Chapter(ABC):
    """
    One thing the story tells: a scene of the video and a slide of the deck.
    """

    title: str
    """
    The title.
    """

    subtitle: str
    """
    What is said below the title.
    """

    lines: tuple[NarratedLine, ...]
    """
    What is said while it is shown; also the notes of the slide.
    """

    take_away: str
    """
    The last line of the slide.
    """

    badge: str = ""
    """
    A short remark, such as the part it belongs to; empty for none.
    """

    @property
    def shown_texts(self) -> list[str]:
        """
        :return: Everything said or shown in the chapter.
        """
        return [
            self.title,
            self.subtitle,
            self.take_away,
            *(line.written for line in self.lines),
            *self.draw_still().texts,
        ]

    @abstractmethod
    def make_video(self) -> HeldSlide:
        """
        :return: What the video shows.
        """

    @abstractmethod
    def draw_still(self) -> Page:
        """
        :return: The picture of the slide.
        """

    def make_scene(self) -> NarratedScene:
        """
        :return: The scene of the video.
        """
        return NarratedScene(
            role_taker=self.make_video(),
            lines=self.lines,
            transition=Transition.CUT,
        )

    def make_slide(self, *, picture_path: Path) -> Slide:
        """
        :param picture_path: Where the picture of the slide is written.
        :return: The slide.
        """
        self.draw_still().image.save(picture_path)
        remark = " · ".join(text for text in (self.badge, self.subtitle) if text)
        return ContentSlide(
            title=self.title,
            items=[
                TextFrame(
                    area=Rectangle(left=0.4, top=0.78, width=12.5, height=0.4),
                    paragraphs=[Paragraph(text=remark)],
                    font_size=14,
                ),
                Picture(
                    path=picture_path, position=Position(x=0.72, y=1.25), width=11.7
                ),
                TakeAway(text=self.take_away),
            ],
            notes="\n".join([self.subtitle, *(line.written for line in self.lines)]),
        )


@dataclass(kw_only=True)
class FigureChapter(Chapter):
    """
    A chapter with a figure that stands still.
    """

    figure: Figure
    """
    The figure.
    """

    shortest: timedelta = timedelta(seconds=4)
    """
    How long it is shown at least.
    """

    def make_video(self) -> HeldSlide:
        frame = StagePage.compose(
            title=self.title,
            subtitle=self.subtitle,
            badge=self.badge,
            body=self.figure.draw(),
        )
        return SingleFrameSlide(
            picture=ColorImage(pixels=frame.pixels.copy()), held_for=self.shortest
        )

    def draw_still(self) -> Page:
        return self.figure.draw()


@dataclass(kw_only=True)
class FilmChapter(Chapter):
    """
    A chapter with recorded runs.
    """

    film: RunFilm
    """
    The runs.
    """

    def make_video(self) -> HeldSlide:
        return self.film

    def draw_still(self) -> Page:
        return self.film.draw_page(second=self.film.playing_time)


@dataclass(kw_only=True)
class MovingChapter(Chapter):
    """
    A chapter with a figure that moves.
    """

    moving: MovingFigure
    """
    The figure.
    """

    @property
    def shown_texts(self) -> list[str]:
        """
        As :attr:`Chapter.shown_texts`, with what is written before the last picture.
        """
        return [*super().shown_texts, *self.moving.shown_texts]

    def make_video(self) -> HeldSlide:
        return self.moving

    def draw_still(self) -> Page:
        return self.moving.draw_body(second=self.moving.playing_time)


# %% the story


@dataclass(kw_only=True)
class VideoBounds:
    """
    How long and how large a video may be.
    """

    shortest_seconds: float = 120.0
    """
    The shortest length.
    """

    longest_seconds: float = 240.0
    """
    The longest length.
    """

    largest_size: int = 32_000_000
    """
    The largest file, in bytes, so that a page can hold it.
    """

    def check_measures(self, *, seconds: float, size: int) -> None:
        """
        :param seconds: How long a video is.
        :param size: How large its file is, in bytes.
        :raises VideoOutOfBounds: If it is outside the bounds.
        """
        fits = self.shortest_seconds <= seconds <= self.longest_seconds
        if not fits or size > self.largest_size:
            raise VideoOutOfBounds(seconds=seconds, size=size)


@dataclass(kw_only=True)
class Story:
    """
    What is told about an experiment, and how it is written to files.
    """

    title: str
    """
    The title.
    """

    opening_words: str
    """
    What stands below the title on the first slide of the deck.
    """

    chapters: list[Chapter]
    """
    The chapters, in order.
    """

    credits: Slide
    """
    The last slide of the deck: where everything comes from.
    """

    megabits_per_second: float = 0.9
    """
    How large the video may become for each second.
    """

    frames_per_second: int = 25
    """
    How many frames a second of the video has.
    """

    bounds: VideoBounds = field(default_factory=VideoBounds)
    """
    How long and how large the video may be.
    """

    @property
    def films(self) -> list[RunFilm]:
        """
        :return: The chapters that show runs.
        """
        return [
            chapter.film
            for chapter in self.chapters
            if isinstance(chapter, FilmChapter)
        ]

    @property
    def production(self) -> VideoProduction:
        """
        :return: What makes the video.
        """
        theme = PredefinedVideoTheme.NEUTRAL
        return VideoProduction(
            storyboard=Storyboard(
                scenes=[chapter.make_scene() for chapter in self.chapters],
                pause=timedelta(seconds=0.35),
            ),
            timeline_style=TimelineStyle(
                frames_per_second=self.frames_per_second,
                overlays=[ProgressBar(theme=theme)],
            ),
            captions=LargeCaption(theme=theme),
            encoder=H264Encoder(preset=EncoderPreset.FAST),
            picture_bit_rate=BitRate(
                amount_per_second=DataSize(
                    magnitude=round(self.megabits_per_second * 1_000_000)
                )
            ),
        )

    def write_video(self, *, path: Path) -> VideoFile:
        """
        :param path: Where the video goes; its transcript goes beside it.
        :return: The video.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        production = self.production
        narrated = production.narrated_timeline()
        path.with_name("transcript.txt").write_text(
            "\n".join(
                f"[{line.starts.total_seconds():5.1f} s] {line.line.written}"
                for line in narrated.narration.lines
            )
            + "\n"
        )
        video = production.written_to(path=path)
        self.bounds.check_measures(
            seconds=narrated.role_taker.duration.total_seconds(),
            size=path.stat().st_size,
        )
        return video

    def make_opening(self, *, picture_path: Path) -> Slide:
        """
        :param picture_path: The picture on the first slide.
        :return: The first slide of the deck.
        """
        title = TextFrame(
            area=Rectangle(left=0.72, top=0.35, width=11.9, height=0.8),
            paragraphs=[Paragraph(text=f"{{b:{self.title}}}")],
            font_size=36,
        )
        words = TextFrame(
            area=Rectangle(left=0.72, top=1.15, width=11.9, height=0.5),
            paragraphs=[Paragraph(text=self.opening_words)],
            font_size=20,
        )
        picture = Picture(
            path=picture_path, position=Position(x=0.72, y=1.95), width=11.9
        )
        return PlainSlide(items=[title, words, picture], title=self.title)

    def write_slides(self, *, folder: Path) -> list[Path]:
        """
        :param folder: Where the slides and their pictures go.
        :return: The PowerPoint and the PDF file.
        """
        pictures = folder / "pictures"
        pictures.mkdir(parents=True, exist_ok=True)
        slides = [
            chapter.make_slide(picture_path=pictures / f"slide_{number:02}.png")
            for number, chapter in enumerate(self.chapters, start=1)
        ]
        deck = Deck(
            title=self.title,
            author="",
            slides=[
                self.make_opening(picture_path=pictures / "slide_01.png"),
                *slides,
                self.credits,
            ],
            theme=replace(
                PredefinedDeckTheme.NEUTRAL.value,
                accent=Color.from_hexadecimal(hexadecimal_color=Ink.TEXT),
            ),
            decoration=PageDecorationWithoutLogo(),
        )
        paths = [folder / "slides.pptx", folder / "slides.pdf"]
        PowerPointRenderer(deck=deck, path=paths[0]).render()
        PDFRenderer(deck=deck, path=paths[1]).render()
        return paths
