"""
Tests that several threads can read the values of one variable at the same time, also
when none of them was read before.
"""

from __future__ import annotations

import sys
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, wait
from copy import deepcopy

import pytest

from krrood.entity_query_language.factories import entity, variable


@pytest.fixture
def often_switching_threads() -> Iterator[None]:
    """
    Let the interpreter switch between threads far more often than it usually does.
    """
    usual_interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    yield
    sys.setswitchinterval(usual_interval)


# %% the first reading


def test_threads_that_read_a_new_variable_first_each_find_every_value(
    often_switching_threads: None,
):
    """
    Each thread finds every value once and in order, and so does a later reading.
    """
    expected = [1, 2, 3]
    with ThreadPoolExecutor(max_workers=2) as executor:
        for _ in range(1000):
            number = variable(int, domain=[1, 2, 3])
            numbers = entity(number).where(number > 0)
            numbers.build()

            readings = [executor.submit(numbers.tolist) for _ in range(2)]

            assert [reading.result() for reading in readings] == [expected] * 2
            assert numbers.tolist() == expected


def test_thread_waits_for_the_value_that_another_one_is_reading():
    """
    A thread that needs a value which another thread is still computing waits for it.
    """
    is_computing, may_continue = threading.Event(), threading.Event()

    def compute_numbers() -> Iterator[int]:
        yield 1
        is_computing.set()
        may_continue.wait()
        yield 2

    numbers = entity(variable(int, domain=compute_numbers()))
    numbers.build()
    with ThreadPoolExecutor(max_workers=2) as executor:
        first_reading = executor.submit(numbers.tolist)
        is_computing.wait()
        second_reading = executor.submit(numbers.tolist)
        # Without waiting, the second thread ends in this time with an error.
        wait([second_reading], timeout=0.2)
        may_continue.set()

        assert first_reading.result() == [1, 2]
        assert second_reading.result() == [1, 2]


# %% copies


def test_copy_of_a_query_that_was_read_gives_the_same_values():
    """
    What makes the threads wait for each other does not keep a query from being copied.
    """
    numbers = entity(variable(int, domain=[1, 2, 3]))
    numbers.tolist()

    assert deepcopy(numbers).tolist() == [1, 2, 3]
