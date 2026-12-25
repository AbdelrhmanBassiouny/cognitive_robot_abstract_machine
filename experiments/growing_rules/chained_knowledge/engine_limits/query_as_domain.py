"""
Smallest program in which what one query concludes is the domain of another query.

It prints what comes out, no result, and what should come out, one result, as with the
list of the same results. Afterwards the first query has no result either. No error is
raised. Without the condition in the second query the result is right.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from krrood.entity_query_language.query.query import Entity
from krrood.entity_query_language.factories import (
    add,
    an,
    deduced_variable,
    entity,
    inference,
    variable,
)


@dataclass(kw_only=True, eq=False)
class CameraFailure:
    """
    A failure.
    """

    cameras_apart: float
    """
    How far the places given by the two cameras differ, in millimetres.
    """


@dataclass(kw_only=True, eq=False)
class MovedCamera:
    """
    What the first query concludes.
    """

    failure: CameraFailure
    """
    The failure that shows it.
    """


def conclude_moved_cameras() -> Entity[MovedCamera]:
    """
    :return: A query that concludes from one of two failures that the camera moved.
    """
    failures = variable(
        CameraFailure,
        domain=[CameraFailure(cameras_apart=12.0), CameraFailure(cameras_apart=3.0)],
    )
    concluded = deduced_variable(MovedCamera)
    query = an(entity(concluded).where(failures.cameras_apart > 9))
    with query:
        add(concluded, inference(MovedCamera)(failure=failures))
    return query


def count_results(*, domain: Iterable[MovedCamera]) -> int:
    """
    :param domain: Where the second query looks.
    :return: How many results the second query has.
    """
    moved = variable(MovedCamera, domain=domain)
    return len(an(entity(moved).where(moved.failure.cameras_apart > 10)).tolist())


if __name__ == "__main__":
    results = conclude_moved_cameras().tolist()
    print("the list as domain comes out:", count_results(domain=results))
    first = conclude_moved_cameras()
    print("the query as domain comes out:", count_results(domain=first))
    print("the first query itself comes out afterwards:", len(first.tolist()))
    print("should come out: 1 all three times")
