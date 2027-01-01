"""
A process that forks while another thread is building expressions.
"""

from __future__ import annotations

import os
import signal
import sys
import threading

from krrood.symbolic_math.symbolic_math import Matrix, Scalar

stop = threading.Event()


def build_expressions() -> None:
    """
    Spends nearly all of its time inside CasADi.
    """
    matrix = Matrix.ones(x=300, y=300)
    while not stop.is_set():
        matrix + matrix


thread = threading.Thread(target=build_expressions)
thread.start()
wait_statuses = []
for _ in range(5):
    child = os.fork()
    if child == 0:
        signal.alarm(5)
        Scalar(1.5) + 1
        os._exit(os.EX_OK)
    wait_statuses.append(os.waitpid(child, 0)[1])
stop.set()
thread.join()
sys.exit(any(wait_statuses))
