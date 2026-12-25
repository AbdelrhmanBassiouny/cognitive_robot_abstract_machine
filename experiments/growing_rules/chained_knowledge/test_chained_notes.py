"""
Tests of the notes in order, of the judging of alarms and of the simple tricks.
"""

from __future__ import annotations

import pytest

from answers import Alarm, FaultKind, NoPlan
from chained_lots import ChainedLot, KnowledgeSize
from chained_scoring import AlarmJudge, AlarmVerdict
from failures import Plan
from notes_desk import (
    EntryCard,
    LookUp,
    LookUpLimit,
    NotesGuard,
    OrderedNotes,
    PatientReader,
)
from small_knowledge import cups, fact, link, number_statements
from statements import LinkStatement
from tricks import EveryPairTrick, SameFamilyTrick, SameStationTrick
from truth import Fault


@pytest.fixture(scope="module")
def notes(practice_lot: ChainedLot) -> OrderedNotes:
    """
    :param practice_lot: A practice lot.
    :return: Its smaller knowledge in order, with cards without a mistake.
    """
    entries = practice_lot.take(size=KnowledgeSize.SMALL)
    cards = {entry.number: EntryCard.from_entry(entry=entry) for entry in entries}
    return OrderedNotes(entries=entries, cards=cards)


# %% looking things up


def test_pages_hold_every_entry_once(notes: OrderedNotes):
    pages = [notes.find_page(station=one) for one in (None, *notes.stations)]
    assert sorted(number for page in pages for number in page) == sorted(
        notes.by_number
    )


def test_looked_up_page_shows_the_sentences_of_a_station(notes: OrderedNotes):
    station = notes.stations[0]
    answer = notes.answer(look_up={"look_up": LookUp.STATIONS, "stations": [station]})
    for number in notes.find_page(station=station):
        assert notes.by_number[number].text in answer


def test_name_is_found_only_at_the_asked_stations_and_everywhere(notes: OrderedNotes):
    card = next(one for one in notes.cards.values() if one.names and one.station)
    found = notes.find_named(names=set(card.names), stations=[card.station])
    assert card.number in found
    assert {notes.cards[one].station for one in found} <= {None, card.station}


def test_search_needs_every_word(notes: OrderedNotes):
    entry = notes.entries[0]
    assert notes.search(words=[f"entry_{entry.number}:", "station"]) == [entry.number]


def test_long_answers_are_cut_and_say_so(notes: OrderedNotes):
    short = OrderedNotes(entries=notes.entries, cards=notes.cards, most_shown=3)
    answer = short.answer(look_up={"look_up": LookUp.EVERYWHERE})
    assert "the first 3" in answer
    assert answer.count("entry_") == 3


def test_unknown_look_up_is_answered_and_not_carried_out(notes: OrderedNotes):
    assert notes.answer(look_up={"look_up": "solve"}) == "There is no such look-up."


def test_every_entry_of_a_fault_can_be_reached_within_the_limit(
    notes: OrderedNotes, practice_lot: ChainedLot
):
    reader = PatientReader(notes=notes)
    needed = [
        reader.count_look_ups(entries=fault.entries)
        for fault in practice_lot.drawn.faults
    ]
    assert None not in needed
    assert max(needed) <= LookUpLimit().needed < LookUpLimit().allowed


# %% the guard


def test_guard_stops_only_what_its_table_forbids(practice_lot: ChainedLot):
    failure = practice_lot.drawn.cases[0].found.failure
    objects = cups(bears=False)
    same = type(objects)(kind=failure.kind, colour=failure.colour, bears=False)
    guard = NotesGuard.from_strengths(strengths={1: [same]})
    answers = [
        guard.check(answer=plan.name, station=station, failure=failure)
        for station in (1, 2)
        for plan in (Plan.SQUEEZE, Plan.PULL_HARDER, Plan.CALL_A_PERSON)
    ]
    assert answers.count(NoPlan.NOTHING) == 1


# %% judging alarms


def test_alarms_are_judged_by_the_clashing_entries():
    planted = Fault(
        kind=FaultKind.CONTRADICTION,
        ends=frozenset({1, 4}),
        entries=frozenset({1, 2, 3, 4}),
    )
    consequence = Fault(
        kind=FaultKind.COVERED, ends=frozenset({5, 6}), entries=frozenset({5, 6})
    )
    judge = AlarmJudge(planted=[planted], everything=[planted, consequence])
    named = [{1, 2}, {1, 4}, {1, 2, 3, 4}, {5, 6}, {1, 2, 3, 4, 5, 6, 7}]
    judged = judge.judge_alarms(
        alarms=[Alarm(kind=FaultKind.COVERED, entries=frozenset(one)) for one in named]
    )
    assert [one.verdict for one in judged] == [
        AlarmVerdict.FALSE,
        AlarmVerdict.FINDS,
        AlarmVerdict.AGAIN,
        AlarmVerdict.TRUE_ANYWAY,
        AlarmVerdict.TOO_LONG,
    ]
    [found] = judge.judge_faults(judged=judged)
    assert not found.is_whole_chain_named
    assert not found.is_kind_named


# %% the tricks


def test_two_entries_never_show_a_deep_fault(practice_lot: ChainedLot):
    truth = practice_lot.make_truth(size=KnowledgeSize.SMALL)
    alarms = EveryPairTrick(said=truth.said).raise_alarms()
    named = {
        fault.depth
        for alarm in alarms
        for fault in practice_lot.drawn.faults
        if fault.ends <= alarm.entries
    }
    assert named == {1, 2}


def test_sorting_by_family_brings_together_what_sorting_by_station_does_not():
    said = number_statements(
        fact(station=1, bears=True),
        link(station=2, model=1),
        fact(station=2, bears=False),
    )
    [alarm] = SameFamilyTrick(said=said).raise_alarms()
    assert alarm.entries == {1, 3}
    assert SameStationTrick(said=said).raise_alarms() == []


def test_card_of_a_link_names_the_other_station(notes: OrderedNotes):
    for number, card in notes.cards.items():
        said = notes.by_number[number].said
        expected = said.model if isinstance(said, LinkStatement) else None
        assert card.built_like == expected
