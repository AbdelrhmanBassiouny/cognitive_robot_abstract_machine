"""
Makes the video and the slides of costly tries.

    python -m costly_tries.video.make --menagerie <folder universal_robots_ur10e> --output <folder>
"""

from __future__ import annotations

import logging
from argparse import ArgumentParser, Namespace
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from experiment_videos.story import Story

from costly_tries.video.look import ArmShapes
from costly_tries.video.story import CostlyTriesStory

# %% steps


def tell_story(*, options: Namespace) -> Story:
    """
    :param options: The options of the command.
    :return: The story.
    """
    return CostlyTriesStory(
        picture_folder=options.output / "robot_pictures",
        arm_shapes=ArmShapes(folder=options.menagerie),
    ).tell()


def draw_share(options: Namespace, film_number: int, panel_number: int) -> None:
    """
    Draws the pictures of one run ahead, in a process of its own.

    :param options: The options of the command.
    :param film_number: The number of a film of the story.
    :param panel_number: The number of a run in it.
    """
    story = tell_story(options=options)
    film = story.films[film_number]
    film.panels = [film.panels[panel_number]]
    film.draw_pictures(frames_per_second=story.frames_per_second)


# %% the command


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--menagerie", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--processes", type=int, default=4)
    parser.add_argument("--only-slides", action="store_true")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    told = tell_story(options=options)
    if not options.only_slides:
        with ProcessPoolExecutor(max_workers=options.processes) as pool:
            shares = [
                pool.submit(draw_share, options, film_number, panel_number)
                for film_number, film in enumerate(told.films)
                for panel_number in range(len(film.panels))
            ]
            for share in shares:
                share.result()
    told.write_slides(folder=options.output)
    if not options.only_slides:
        told.write_video(path=options.output / "video.mp4")
