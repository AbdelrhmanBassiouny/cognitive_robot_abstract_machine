"""
How many structures of a relation left open are grounded.
"""

from __future__ import annotations

import itertools
import operator
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

# %% the limits of the structures of an open relation


@dataclass(kw_only=True)
class OpenStructureLimits:
    """
    How many structures of a relation left open with ``...`` are grounded, the most
    probable first among those of an allowed number of parts.
    """

    minimum_remaining_probability: float = 0.01
    """
    The share of the probability of the allowed structures left out below which no more
    are grounded.
    """

    maximum_number_of_structures: int = 64
    """
    The most structures grounded for one relation.
    """

    minimum_number_of_parts: int = 0
    """
    The fewest parts a structure gives a relation.
    """

    maximum_number_of_parts: int | None = None
    """
    The most parts a structure gives a relation; when ``None``, as many as the relation
    held in any training instance.
    """

    def allows_number_of_parts(self, *, number_of_parts: int) -> bool:
        """
        Check a number of parts against the minimum and the maximum.

        :param number_of_parts: How many parts a structure gives a relation.
        :return: Whether a structure of that many parts is grounded.
        """
        return number_of_parts >= self.minimum_number_of_parts and (
            self.maximum_number_of_parts is None
            or number_of_parts <= self.maximum_number_of_parts
        )

    def most_probable_kept(self, *, probabilities: npt.NDArray[np.float64]) -> int:
        """
        Count the most probable structures that are grounded.

        :param probabilities: The probabilities of the allowed structures, most probable
            first, summing to one.
        :return: How many of the first structures are kept, until those left out hold
            less than :attr:`minimum_remaining_probability` or the maximum number is
            reached.
        """
        remaining_probabilities = itertools.accumulate(
            probabilities, operator.sub, initial=1.0
        )
        candidates = enumerate(zip(probabilities, remaining_probabilities))
        return next(
            (
                kept
                for kept, (probability, remaining_probability) in candidates
                if self.keeps_no_more(
                    kept=kept,
                    probability=probability,
                    remaining_probability=remaining_probability,
                )
            ),
            len(probabilities),
        )

    def keeps_no_more(
        self, *, kept: int, probability: float, remaining_probability: float
    ) -> bool:
        """
        Decide whether the structures kept so far are all that are grounded.

        :param kept: How many structures are kept so far.
        :param probability: The probability of the next structure.
        :param remaining_probability: The probability of the structures not kept so
            far.
        :return: Whether the next structure is left out, and every one after it.
        """
        return (
            remaining_probability < self.minimum_remaining_probability
            or kept == self.maximum_number_of_structures
            or probability == 0.0
        )
