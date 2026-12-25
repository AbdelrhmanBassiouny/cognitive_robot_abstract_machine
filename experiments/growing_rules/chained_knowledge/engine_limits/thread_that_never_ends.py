"""
Smallest program in which a thread uses the entity query language and never ends.

The first attribute that a program reads from a query variable loads about 2600 modules.
One of them, ``dnutils``, takes from the thread that loads it the lock that tells its
end. It prints whether the thread has ended when the time limit is over.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from threading import Thread

from krrood.entity_query_language.factories import variable


@dataclass(kw_only=True)
class CameraFailure:
    """
    A failure that a query is about.
    """

    cameras_apart: float
    """
    How far the places given by the two cameras differ, in millimetres.
    """


def read_attribute() -> None:
    """
    Read an attribute of a query variable, as the first condition of every rule does.
    """
    variable(CameraFailure, domain=[]).cameras_apart
    print("the thread has done its work", flush=True)


def ends_in_time(*, seconds: float) -> bool:
    """
    :param seconds: How long to wait.
    :return: Whether a thread that reads an attribute has ended by then.
    """
    # Python does not wait for a daemon at its own end, so this program always ends.
    thread = Thread(target=read_attribute, daemon=True)
    thread.start()
    thread.join(seconds)
    return not thread.is_alive()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=30.0)
    arguments = parser.parse_args()
    print("comes out: the thread has ended:", ends_in_time(seconds=arguments.seconds))
    print("should come out: the thread has ended: True")
    print(
        "a second thread, with everything loaded:",
        ends_in_time(seconds=arguments.seconds),
    )
