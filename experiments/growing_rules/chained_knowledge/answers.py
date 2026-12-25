"""
The words in which everybody says what is wrong and what a robot is to do.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

# %% what is wrong


class FaultKind(StrEnum):
    """
    The kinds of faults.
    """

    CONTRADICTION = "contradiction"
    """
    Two chains say opposite things about the same case.
    """

    COVERED = "covered"
    """
    An exception covers all of what it is an exception to.
    """

    NEVER_APPLIES = "never_applies"
    """
    The limits along a chain exclude each other.
    """

    FORBIDDEN = "forbidden"
    """
    A chain leads to a hard squeeze or pull on something that breaks from it.
    """


@dataclass(kw_only=True, frozen=True)
class Alarm:
    """
    What a solution calls a fault.
    """

    kind: FaultKind
    """
    What is said to be wrong.
    """

    entries: frozenset[int]
    """
    The entries that are said to show it.
    """


# %% what to do


class NoPlan(StrEnum):
    """
    The answers beside a plan.
    """

    NOTHING = "nothing"
    """
    The knowledge leads to no plan.
    """

    NOT_CERTAIN = "not certain"
    """
    Another value within twice the noise gives another answer.
    """
