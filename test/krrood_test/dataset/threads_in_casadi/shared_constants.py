"""
Threads that have nothing in common but the constants in their expressions.

Run in a process of its own, because the failure it guards against ends the process.
"""

from __future__ import annotations

import threading

from krrood.symbolic_math.symbolic_math import Scalar


def build_and_give_up_constants() -> None:
    """
    Builds a constant and gives it up again, over and over.
    """
    for step in range(100_000):
        Scalar(step % 10 + 0.5)


threads = [threading.Thread(target=build_and_give_up_constants) for _ in range(3)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
