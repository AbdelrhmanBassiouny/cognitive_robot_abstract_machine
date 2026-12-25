"""
Tests of what the saved answers of step 2 show; the README names these numbers.
"""

from __future__ import annotations

import pytest

from chained_lots import ChainedLot, KnowledgeSize
from count import SolutionName
from decision_lines import WritingOutcome
from recording import DecisionRecorder
from saved_answers import SavedAnswers, count_longest_tree

# %% the notes


def test_notes_missed_only_what_stands_on_a_page_nobody_finished() -> None:
    read = SavedAnswers().judge_pages()
    assert len(read.finished) == 19
    assert read.unfinished == {"Station 45", "Station 96"}
    assert not any(alarm.is_false for alarm in read.alarms)
    missed = [fault.fault for fault in read.faults if fault.alarm is None]
    assert [fault.entries for fault in missed] == [{1333}, {385}]
    texts = {entry.number: entry.text for entry in SavedAnswers().lot.entries}
    assert all("At station 45" in texts[number] for number in (1333, 385))


# %% Python and rules


@pytest.mark.parametrize(
    ("solution", "number", "written"),
    [
        *[(SolutionName.PYTHON, number, 500) for number in (1, 2, 3, 4)],
        *[(SolutionName.RULES, number, 500) for number in (1, 2, 3)],
        (SolutionName.RULES, 4, 400),
    ],
)
def test_every_written_entry_means_what_its_sentence_says(
    solution: SolutionName, number: int, written: int
) -> None:
    saved = SavedAnswers()
    found = saved.read_written(solution=solution, number=number)
    assert len(found.texts) == written
    recorder = DecisionRecorder(lot=saved.lot, size=KnowledgeSize.SMALL)
    lines = recorder.record_writing(solution=found)
    wrong = {line.entry for line in lines if line.decision is WritingOutcome.WRONG}
    assert not wrong & found.texts.keys()


# %% rule trees


def test_longest_rule_tree_is_far_from_the_limit_of_the_engine() -> None:
    longest = [
        count_longest_tree(
            lot=ChainedLot.load(lot_number=number), size=KnowledgeSize.LARGE
        )
        for number in (1, 2, 3, 101, 102)
    ]
    assert longest == [33, 32, 30, 31, 28]
