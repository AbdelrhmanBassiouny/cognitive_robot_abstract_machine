"""
A use case told as a story.

A test marked ``@pytest.mark.story(title, goal=..., result=...)`` is the story of one use case:
``goal`` says what a reader should understand at its end, ``result`` asks the question the use
case answers. Each ``with part(question):`` block of its body is one part of the story: the
lines inside answer the question the part names, with what the parts before it left behind. A
``with part(...)`` inside another is a step inside that part.

The story opens on its example: the part marked ``example="query"`` builds what the use case asks,
and the part marked ``example="result"`` checks, with its asserts, what comes back.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator


@contextmanager
def part(asks: str, why: str = "", answer: str = "", draws: dict[str, Any] | None = None, example: str = "") -> Iterator[None]:
    """
    One part of a story.

    :param asks: The question the lines inside answer.
    :param why: Why the question is asked at this point of the story.
    :param answer: The answer the lines inside give, in one sentence.
    :param draws: The value a reader of the story is shown as a picture: ``of`` names the function
        as ``Class.method``; ``read`` says which of its values (``gives`` by default, ``given.<name>``
        for an argument); ``tiles`` the attribute path drawn per item, and ``tally``, ``dots``,
        ``share`` or ``shares`` how the items are counted or weighed.
    :param example: ``"query"`` for the one part that builds what the story asks, ``"result"`` for
        the one part that checks what comes back; empty for every other part.
    """
    yield
