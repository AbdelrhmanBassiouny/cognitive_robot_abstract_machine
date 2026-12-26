"""
Makes the video and the slides of one experiment from its telling.

python -m experiment_videos.make <telling.py> --output <a folder outside git>

A telling is a Python file that binds ``telling`` to an :class:`ExperimentTelling`. It
holds text from the private records, so it is kept outside this repository.
"""

from __future__ import annotations

import logging
import runpy
from argparse import ArgumentParser
from pathlib import Path

from experiment_videos.telling import SpokenDifference, write_review_pictures

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("telling", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--only-pictures", action="store_true")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    story = runpy.run_path(str(options.telling))["telling"].tell()
    write_review_pictures(story=story, folder=options.output / "review")
    for difference in SpokenDifference.find_all(chapters=story.chapters):
        print(f"written: {difference.written}\n spoken: {difference.spoken}")
    if not options.only_pictures:
        story.write_slides(folder=options.output)
        story.write_video(path=options.output / "video.mp4")
