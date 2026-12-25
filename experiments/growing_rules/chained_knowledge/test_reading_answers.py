"""
Tests of reading what a language model answers, also when it is written wrongly.
"""

from __future__ import annotations

import pytest

from answers import FaultKind
from chained_lots import ChainedLot
from chained_prompts import list_example_statements
from entry_languages import (
    EntryLanguage,
    EntryTrial,
    MeaningComparison,
    PythonLanguage,
    RulesLanguage,
)
from failures import ObjectKind
from replies import AlarmReader, AnswerReader, CardReader, TableReader

# %% answers in JSON


@pytest.mark.parametrize(
    "wrong",
    [
        {"kind": "contradiction", "entries": [1, 99]},
        {"kind": "contradiction", "entries": [1, "many"]},
        {"kind": "contradiction", "entries": []},
        {"kind": "contradiction", "entries": [1, 2, 3, 4, 5, 6, 7]},
        {"kind": "odd", "entries": [1, 2]},
        {"entries": [1, 2]},
        "a contradiction",
    ],
)
def test_wrong_alarm_is_reported_and_spoils_no_other(wrong: object):
    reader = AlarmReader(known=set(range(1, 8)))
    right = {"kind": "covered", "entries": [1, "entry_2"], "because": "so"}
    reply = {"faults": [wrong, right]}
    assert reader.find_fault(reply) is not None
    [read] = reader.read(reply=reply)
    assert (read.alarm.kind, read.alarm.entries) == (FaultKind.COVERED, {1, 2})


def test_alarm_about_a_new_entry_has_to_name_it():
    reader = AlarmReader(known={1, 2, 3}, newcomer=3)
    named, other = (
        {"faults": [{"kind": "covered", "entries": some}]} for some in ([1, 3], [1, 2])
    )
    assert reader.find_fault(named) is None
    assert reader.find_fault(other) is not None


def test_missing_and_impossible_answers_are_reported():
    reader = AnswerReader(numbers={1, 2})
    slow = {"failure": 1, "answer": "SLOW"}
    assert reader.find_fault({"answers": [slow]}) is not None
    unknown = {"failure": 2, "answer": "DANCE"}
    assert reader.find_fault({"answers": [slow, unknown]}) is not None
    nothing = {"failure": 2, "answer": "nothing"}
    assert reader.find_fault({"answers": [slow, nothing]}) is None


def test_card_with_another_form_is_reported():
    reader = CardReader(numbers={1, 2})
    card = {"entry": 1, "station": 7, "built_like": None, "names": ["Willow"]}
    odd = {"entry": 2, "station": 7, "names": "willow"}
    assert reader.find_fault({"cards": [card, odd]}) is not None
    [read] = reader.read(reply={"cards": [card, odd]})
    assert (read.station, read.names) == (7, {"willow"})


def test_table_keeps_what_can_be_read():
    reader = TableReader(stations=[7, 12])
    white = {"kind": "CUP", "colour": "WHITE"}
    reply = {"stations": {"7": [white, {"kind": "SPOON", "colour": "WHITE"}]}}
    assert reader.find_fault(reply) is not None
    assert reader.read(reply=reply) == {7: {(ObjectKind.CUP, "WHITE")}, 12: set()}


@pytest.mark.parametrize("reader", [AlarmReader(known={1}), AnswerReader(numbers={1})])
@pytest.mark.parametrize("reply", [None, {}])
def test_nothing_is_read_from_no_answer(
    reader: AlarmReader | AnswerReader, reply: dict | None
):
    assert reader.read(reply=reply) == []


# %% written entries


@pytest.fixture(params=[PythonLanguage(), RulesLanguage()], ids=["python", "rules"])
def language(request: pytest.FixtureRequest) -> EntryLanguage:
    """
    :param request: The test.
    :return: One form after the other.
    """
    return request.param


def test_written_examples_are_split_and_can_be_used(
    language: EntryLanguage, practice_lot: ChainedLot
):
    texts = language.split(text=language.write_examples())
    assert texts.keys() == list_example_statements().keys()
    trial = EntryTrial(
        language=language, failures=[practice_lot.drawn.cases[0].found.failure]
    )
    assert not any(
        trial.find_fault(number=number, text=text) for number, text in texts.items()
    )


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("station", "place"),
        ("arm_shaking", "arm_shakes"),
        ("acorn", "nut"),
        ("3.5", "missing"),
        ("> ", ">>> "),
    ],
)
def test_entry_that_cannot_be_used_is_reported(
    language: EntryLanguage, practice_lot: ChainedLot, old: str, new: str
):
    text = language.split(text=language.write_examples())[9004]
    trial = EntryTrial(
        language=language, failures=[practice_lot.drawn.cases[0].found.failure]
    )
    assert trial.find_fault(number=9004, text=text.replace(old, new)) is not None


@pytest.mark.parametrize(
    ("number", "old", "new"),
    [
        (9001, "901", "902"),
        (9002, "BLUE", "RED"),
        (9003, "902", "901"),
        (9004, "3.5", "3"),
        (9005, "<", ">"),
        (9006, "GREY", "RED"),
    ],
)
def test_other_meaning_is_noticed(
    language: EntryLanguage, number: int, old: str, new: str
):
    texts = language.split(text=language.write_examples())
    right, wrong = (
        language.read(text=language.join(texts={number: text})).read_entry(
            number=number
        )
        for text in (texts[number], texts[number].replace(old, new))
    )
    comparison = MeaningComparison()
    assert comparison.is_same(one=right, other=right)
    assert not comparison.is_same(one=right, other=wrong)
