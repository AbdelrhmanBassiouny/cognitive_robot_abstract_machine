"""
Thread-safety behaviour of :mod:`krrood.symbolic_math.symbolic_math`.

Building and compiling expressions from multiple threads, each owning its own
:class:`~krrood.symbolic_math.symbolic_math.CompiledFunction`, is safe even when the
threads share the same :class:`~krrood.symbolic_math.symbolic_math.FloatVariable`
instances or the same source expression. Sharing one *compiled* function across threads
is also safe: :meth:`CompiledFunction.__call__` binds arguments into, and evaluates
from, a single reusable output buffer to avoid allocating on every call, and that
bind-then-evaluate sequence is serialised by a per-instance lock.
"""

from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

import casadi
import numpy as np
import pytest
from typing_extensions import Any, Callable

import krrood.symbolic_math.symbolic_math as sm
from krrood.symbolic_math.exceptions import CasadiBypassesLockError

# %% safe patterns: independent state per thread, shared read-only graph nodes


def test_concurrent_float_variable_creation_keeps_registry_consistent():
    """
    Creating many :class:`~krrood.symbolic_math.symbolic_math.FloatVariable` instances
    from multiple threads at once must not corrupt the shared, class-level
    ``FloatVariable._registry``: each thread's own expression must report back exactly
    the variables that thread created, with no variables lost or borrowed from another
    thread.
    """
    variables_per_thread = 200
    thread_count = 8
    errors: list[BaseException] = []
    mismatched_threads: list[int] = []
    lock = threading.Lock()

    def create_and_check(thread_index: int) -> None:
        try:
            variables = [
                sm.FloatVariable(name=f"registry_t{thread_index}_v{i}")
                for i in range(variables_per_thread)
            ]
            expression = sm.Scalar(0)
            for variable in variables:
                expression = expression + variable
            found_variables = expression.free_variables()
            if set(map(id, found_variables)) != set(map(id, variables)):
                with lock:
                    mismatched_threads.append(thread_index)
        except BaseException as error:
            with lock:
                errors.append(error)

    threads = [
        threading.Thread(target=create_and_check, args=(i,))
        for i in range(thread_count)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert mismatched_threads == []


def test_concurrent_jacobians_over_shared_variables_stay_correct():
    """
    Threads that build different expressions from the same shared
    :class:`~krrood.symbolic_math.symbolic_math.FloatVariable` instances, then each
    compile and evaluate their own
    :class:`~krrood.symbolic_math.symbolic_math.CompiledFunction`, must get correct,
    uncorrupted results: nothing here is written to shared mutable state, only read.
    """
    x = sm.FloatVariable(name="jacobian_shared_x")
    y = sm.FloatVariable(name="jacobian_shared_y")
    thread_count = 24
    x_value, y_value = 2.0, 3.0
    errors: list[BaseException] = []
    mismatches: list[tuple[int, float, float]] = []
    lock = threading.Lock()

    def build_compile_and_check(thread_index: int) -> None:
        power = thread_index + 1
        try:
            expression = (x**power) * y + x * y
            jacobian = expression.jacobian(variables=[x, y])
            compiled = jacobian.compile(
                parameters=sm.VariableParameters.from_lists([x, y])
            )
            result = compiled(np.array([x_value, y_value]))
            expected_dx = power * x_value ** (power - 1) * y_value + y_value
            expected_dy = x_value**power + x_value
            if not np.isclose(result[0, 0], expected_dx) or not np.isclose(
                result[0, 1], expected_dy
            ):
                with lock:
                    mismatches.append((thread_index, result[0, 0], result[0, 1]))
        except BaseException as error:
            with lock:
                errors.append(error)

    threads = [
        threading.Thread(target=build_compile_and_check, args=(i,))
        for i in range(thread_count)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert mismatches == []


# %% threads whose expressions share constants

THREAD_SCRIPTS = Path(__file__).parents[1] / "dataset" / "threads_in_casadi"
"""
The programs that use CasADi from several threads.
"""


def run_thread_script(*, name: str) -> subprocess.CompletedProcess:
    """
    Run a program in a process of its own, which may crash or hang without taking the
    test run along.

    :param name: The file name of the program in :data:`THREAD_SCRIPTS`.
    """
    return subprocess.run(
        [sys.executable, "-W", "ignore", str(THREAD_SCRIPTS / name)],
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_threads_sharing_only_constants_do_not_crash():
    """
    CasADi keeps one node per constant for the whole process, so threads that never
    touch each other's expressions still give up and look up the same nodes.
    """
    result = run_thread_script(name="shared_constants.py")
    assert (result.returncode, result.stderr) == (0, "")


def waits_for_the_casadi_lock(*, operation: Callable[[], Any]) -> bool:
    """
    :param operation: Run in another thread while this one holds the CasADi lock.
    :return: Whether the operation finished only after the lock was released.
    """
    finished = threading.Event()

    def operate() -> None:
        operation()
        finished.set()

    thread = threading.Thread(target=operate, daemon=True)
    with sm.CasadiLock():
        thread.start()
        is_blocked = not finished.wait(timeout=0.2)
    assert finished.wait(timeout=5)
    return is_blocked


def test_building_an_expression_waits_for_the_casadi_lock():
    """
    Building an expression looks up the nodes of its constants.
    """
    assert waits_for_the_casadi_lock(operation=lambda: sm.Scalar(1.5))


def create_function() -> casadi.Function:
    """
    :return: A function whose expression uses a constant that nothing else uses.
    """
    variable = casadi.SX.sym("x")
    return casadi.Function("f", [variable], [variable * 2.5])


def create_deserializer() -> casadi.StringDeserializer:
    """
    :return: A deserializer that remembers the nodes of the expression it has read.
    """
    serializer = casadi.StringSerializer()
    serializer.pack(casadi.SX.sym("x") * 2.5)
    deserializer = casadi.StringDeserializer(serializer.encode())
    deserializer.unpack()
    return deserializer


@pytest.mark.parametrize(
    "create_node_holder",
    [
        lambda: sm.Scalar(2.5).casadi_sx,
        create_function,
        lambda: create_function().buffer()[0],
        lambda: create_function()(casadi.MX.sym("y")),
        create_deserializer,
    ],
    ids=["expression", "function", "buffer", "function call", "deserializer"],
)
def test_giving_up_a_node_holder_leaves_its_deletion_to_the_next_casadi_call(
    create_node_holder,
):
    """
    Whatever holds expression nodes frees them when it is deleted, which must neither
    happen while another thread is inside CasADi nor wait for that thread.
    """
    node_holders = [create_node_holder()]
    native_object = vars(node_holders[0])["this"]
    reference_count = sys.getrefcount(native_object)
    with sm.CasadiLock():
        thread = threading.Thread(target=node_holders.clear, daemon=True)
        thread.start()
        thread.join(timeout=5)
        assert node_holders == []
        assert sys.getrefcount(native_object) == reference_count
    casadi.SX(1)
    assert sys.getrefcount(native_object) == reference_count - 1


def test_calling_a_compiled_function_does_not_wait_for_the_casadi_lock():
    """
    A control loop calls its compiled functions while other threads build expressions.
    """
    variable = sm.FloatVariable(name="x")
    function = (variable * 2.5).compile()
    assert not waits_for_the_casadi_lock(operation=lambda: function(np.array([1.0])))


def test_casadi_without_a_class_to_guard_is_an_error(monkeypatch):
    """
    A CasADi that marks the classes owning native objects differently is refused.
    """
    for member in vars(casadi.casadi).values():
        if isinstance(member, type) and "__swig_destroy__" in vars(member):
            monkeypatch.delattr(member, "__swig_destroy__")
    with pytest.raises(CasadiBypassesLockError):
        sm.CasadiLock.guard_casadi()


def test_process_exits_while_a_daemon_thread_holds_the_casadi_lock():
    """
    The interpreter stops daemon threads without releasing their locks, and then deletes
    the remaining expressions, which must neither hang nor report an error.
    """
    result = run_thread_script(name="exit_during_a_daemon_thread.py")
    assert (result.returncode, result.stderr) == (0, "")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot fork")
def test_forked_process_builds_expressions():
    """
    A process forked while another thread is inside CasADi can use CasADi itself.
    """
    result = run_thread_script(name="fork_during_a_thread.py")
    assert (result.returncode, result.stderr) == (0, "")


# %% the fixed bug: one CompiledFunction instance shared across threads


def test_concurrent_calls_to_a_shared_compiled_function_are_correct():
    """
    A single :class:`~krrood.symbolic_math.symbolic_math.CompiledFunction` instance,
    called concurrently from many threads with distinct inputs, must return the result
    for the calling thread's own input.

    :meth:`~krrood.symbolic_math.symbolic_math.CompiledFunction.__call__` serialises
    binding arguments into, and evaluating from, the shared output buffer, so one
    thread can no longer observe another thread's in-flight input or result.
    """
    x = sm.FloatVariable(name="shared_compiled_function_x")
    compiled = (x * x).compile(parameters=sm.VariableParameters.from_lists([x]))
    thread_count = 16
    calls_per_thread = 50
    errors: list[BaseException] = []
    mismatches: list[tuple[int, float, float]] = []
    lock = threading.Lock()

    def hammer(thread_index: int) -> None:
        value = float(thread_index + 1)
        expected = value * value
        try:
            for _ in range(calls_per_thread):
                result = compiled(np.array([value]))
                if not np.isclose(result[0], expected):
                    with lock:
                        mismatches.append((thread_index, value, float(result[0])))
        except BaseException as error:
            with lock:
                errors.append(error)

    threads = [threading.Thread(target=hammer, args=(i,)) for i in range(thread_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert mismatches == []
