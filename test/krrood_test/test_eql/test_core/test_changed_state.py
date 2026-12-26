"""
Folding the changes a query yields into the state they make of the one it is evaluated
in.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.core.variable import InstantiatedVariable
from krrood.entity_query_language.factories import (
    a,
    changed_state,
    inference,
    variable,
)
from krrood.entity_query_language.ground_term import (
    AttributeTerm,
    CallResults,
    LiveTermReader,
)
from ...dataset.term_readers import (
    AssignedValueReader,
    AssignmentChange,
    DisagreeingAssignments,
    Gauge,
    RecordingReader,
)

# %% helpers


def reading_changes(
    *, gauges: list[Gauge], reading_offset: int
) -> InstantiatedVariable[AssignmentChange]:
    """
    :param gauges: The gauges to change.
    :param reading_offset: What each gauge's new reading adds to its reading in the state.
    :return: The query of one change per gauge, assigning it its new reading.
    """
    gauge = variable(Gauge, domain=gauges)
    term = inference(AttributeTerm)(instance=gauge, attribute_name="reading")
    return inference(AssignmentChange)(
        assigned_values={term: gauge.reading + reading_offset}
    )


# %% folding changes


def test_changes_of_every_binding_are_applied_to_the_evaluation_s_state():
    first, second = Gauge(reading=1), Gauge(reading=2)
    state = AssignedValueReader(
        assigned_values={AttributeTerm(instance=first, attribute_name="reading"): 10}
    )
    changes = reading_changes(gauges=[first, second], reading_offset=1)

    (changed,) = changed_state(changes, empty_change=AssignmentChange()).tolist(
        state=state
    )

    assert a(Gauge).from_(domain=[first, second]).reading.tolist(state=changed) == [
        11,
        3,
    ]


def test_no_changes_leave_the_evaluation_s_state_as_the_empty_change_makes_it():
    gauge = Gauge(reading=1)
    state = AssignedValueReader(
        assigned_values={AttributeTerm(instance=gauge, attribute_name="reading"): 5}
    )
    changes = reading_changes(gauges=[], reading_offset=1)

    (changed,) = changed_state(changes, empty_change=AssignmentChange()).tolist(
        state=state
    )

    assert changed == state


def test_changes_are_merged_as_simultaneous_changes():
    gauge = Gauge(reading=1)
    term = AttributeTerm(instance=gauge, attribute_name="reading")
    disagreeing = variable(
        AssignmentChange,
        domain=[
            AssignmentChange(assigned_values={term: 2}),
            AssignmentChange(assigned_values={term: 3}),
        ],
    )

    with pytest.raises(DisagreeingAssignments):
        changed_state(disagreeing, empty_change=AssignmentChange()).tolist()


# %% applying a change to each reader


def test_change_to_the_live_objects_is_what_the_change_reads_by_itself():
    term = AttributeTerm(instance=Gauge(reading=1), attribute_name="reading")
    change = AssignmentChange(assigned_values={term: 2})

    changed = LiveTermReader().apply_change(change=change)

    assert changed == AssignedValueReader(assigned_values={term: 2})


@pytest.mark.parametrize(
    "wrap",
    [
        lambda reader: CallResults(term_reader=reader),
        lambda reader: RecordingReader(recorded_reader=reader),
    ],
    ids=["call results", "recording"],
)
def test_reader_that_wraps_another_applies_a_change_to_the_reader_it_wraps(wrap):
    first, second = (
        AttributeTerm(instance=Gauge(reading=1), attribute_name="reading")
        for _ in range(2)
    )
    wrapped = AssignedValueReader(assigned_values={first: 5})
    change = AssignmentChange(assigned_values={second: 6})

    changed = wrap(wrapped).apply_change(change=change)

    assert changed == AssignedValueReader(assigned_values={first: 5, second: 6})
