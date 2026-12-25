"""
Puts the pictures of one chain side by side.

python sheet.py <record> <folder with its pictures> <picture>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

# %% sheet


def make_sheet(
    *, record: dict, folder: Path, width: int = 480, height: int = 360
) -> Image:
    """
    :param record: The record of the chain.
    :param folder: Its pictures.
    :param width: The width of one picture in pixels.
    :param height: Its height.
    :return: One column a job in the order they were done: before its turn, after its
        turn, and when all five were over.
    """
    rows = ("before", "after", "end")
    order = record["order"]
    sheet = Image.new("RGB", (len(order) * width, len(rows) * height))
    pen = ImageDraw.Draw(sheet)
    for column, job in enumerate(order):
        for row, moment in enumerate(rows):
            corner = (column * width, row * height)
            picture = Image.open(folder / f"{job}_{moment}.jpg").resize((width, height))
            sheet.paste(picture, corner)
            label = f"{column + 1} {job}: {moment}"
            box = pen.textbbox((corner[0] + 6, corner[1] + 6), label, font_size=18)
            pen.rectangle(box, fill="white")
            pen.text((corner[0] + 6, corner[1] + 6), label, fill="black", font_size=18)
    return sheet


if __name__ == "__main__":
    source = json.loads(Path(sys.argv[1]).read_text())
    make_sheet(record=source, folder=Path(sys.argv[2])).save(sys.argv[3], quality=85)
