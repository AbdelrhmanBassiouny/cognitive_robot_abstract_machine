"""
A use case told as a story.

A test marked ``@pytest.mark.story(title)`` is the story of one use case. Each
``with part(question):`` block of its body is one part of the story: the lines inside answer the
question the part names, with what the parts before it left behind.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator


@contextmanager
def part(asks: str) -> Iterator[None]:
    """
    One part of a story.

    :param asks: The question the lines inside answer.
    """
    yield
