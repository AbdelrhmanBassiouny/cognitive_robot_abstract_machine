"""
What one small program shows: what should come out, and what does.
"""

from __future__ import annotations

from dataclasses import dataclass

from typing_extensions import Any


@dataclass(kw_only=True)
class Shown:
    """
    What a program was expected to give and what it gave.
    """

    should_be: Any
    """
    What a reader of the program expects, worked out without the engine.
    """

    came_out: Any
    """
    What the engine gave.
    """

    detail: Any = None
    """
    More of what the engine gave, for a reader.
    """

    judged_right: bool | None = None
    """
    What a person who read the two said, where a comparison by program is too strict, as
    with sentences; ``None`` where the program compares.
    """

    @property
    def as_expected(self) -> bool:
        """
        :return: Whether the engine gave what a reader expects.
        """
        if self.judged_right is not None:
            return self.judged_right
        return bool(self.should_be == self.came_out)


def names_of(things: Any) -> list[str]:
    """
    :param things: Things that have a name.
    :return: Their names in the order of the alphabet, repeated ones repeated.
    """
    return sorted(thing.name for thing in things)
