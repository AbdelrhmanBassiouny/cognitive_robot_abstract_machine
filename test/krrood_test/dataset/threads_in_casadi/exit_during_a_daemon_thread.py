"""
A process that ends while a daemon thread is still building expressions.
"""

from __future__ import annotations

import colorsys
import threading

from krrood.symbolic_math.symbolic_math import CasadiLock, Scalar

lock_is_held = threading.Event()


def hold_the_lock_forever() -> None:
    """
    Stands in for a thread that the exiting interpreter stops inside CasADi.
    """
    with CasadiLock():
        lock_is_held.set()
        threading.Event().wait()


# Only the attributes of a module that no running thread uses are deleted at exit.
colorsys.expression = Scalar(1.5)
threading.Thread(target=hold_the_lock_forever, daemon=True).start()
lock_is_held.wait()
