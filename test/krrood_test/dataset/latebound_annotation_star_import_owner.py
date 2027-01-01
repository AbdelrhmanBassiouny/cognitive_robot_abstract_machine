"""
A dataclass whose annotation is bound by a star import under ``TYPE_CHECKING``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from typing_extensions import TYPE_CHECKING

if TYPE_CHECKING:
    from .latebound_annotation_type import *


@dataclass(kw_only=True)
class OwnerWithStarImportedAnnotation:
    """
    A dataclass annotated with a type its module names only through a star import.
    """

    value: LateBoundAnnotationType | None = field(default=None)
    """
    A value of the star-imported type.
    """
