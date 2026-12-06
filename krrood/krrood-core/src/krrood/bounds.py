"""
The lower and upper corner of an axis-aligned region, and positions within it.
"""

from __future__ import annotations

from dataclasses import dataclass

from typing_extensions import Generic, TypeVar

from krrood.patterns.interface import Interface
from krrood.patterns.subclass_safe_generic import SubClassSafeGeneric

# %% the corners of an axis-aligned region

T = TypeVar("T")


class BoundsInterface(Generic[T], SubClassSafeGeneric, Interface):
    """
    The lower and upper corner of an axis-aligned region.
    """

    lower: T
    """
    The corner with the smallest coordinate on every axis.
    """

    upper: T
    """
    The corner with the largest coordinate on every axis.
    """


@dataclass(kw_only=True)
class Bounds(BoundsInterface[T]):
    """
    The lower and upper corner of an axis-aligned region, stored as given.
    """

    lower: T
    """
    The corner with the smallest coordinate on every axis.
    """

    upper: T
    """
    The corner with the largest coordinate on every axis.
    """

    def interpolated(self, *, share: float) -> T:
        """
        :param share: How far along the region, from ``0`` at :attr:`lower` to ``1`` at
            :attr:`upper`.
        :return: The point that far along on every axis.
        """
        return self.lower + share * (self.upper - self.lower)

    def share_along_region(self, *, value: T) -> T:
        """
        :param value: A point.
        :return: How far along the region it lies on every axis, ``0`` at :attr:`lower`
            and ``1`` at :attr:`upper`; the inverse of :meth:`interpolated`.
        """
        return (value - self.lower) / (self.upper - self.lower)
