"""
A use case told as a story.

A test marked ``@pytest.mark.story(title, goal=..., result=...)`` is the story of one use case:
``goal`` says what a reader should understand at its end, ``result`` asks the question the use
case answers. Each ``with part(question):`` block of its body is one part of the story: the
lines inside answer the question the part names, with what the parts before it left behind.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator


@contextmanager
def part(asks: str, why: str = "", answer: str = "") -> Iterator[None]:
    """
    One part of a story.

    :param asks: The question the lines inside answer.
    :param why: Why the question is asked at this point of the story.
    :param answer: The answer the lines inside give, in one sentence.
    """
    yield
