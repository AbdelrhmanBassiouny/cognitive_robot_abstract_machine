"""
Tests of the growing knowledge: how it is drawn, what is found in it and what counts.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field, replace

import pytest

from drawing import KnowledgeDrawer, PlantedFault
from entries import Demand, Limit, Situation
from failures import Colour, Ending, ObjectKind, Plan
from faults import Alarm, FaultFinder, FaultKind, differs
from forms import FormName
from keepers import NotesKeeper
from known_entries import EverydaySpeech, KnownEntry, Style
from language_model import Usage
from run_growing import GrowingRun
from prepare_lots import SecondOpinion, compare
from written import PythonKeeper, RulesKeeper

# %% entries made up for the tests


def make_situation(*limits: tuple[str, bool, float], **changes) -> Situation:
    """
    :param limits: The name of a measurement, whether it has to be above, and the bound.
    :param changes: What differs from a red cup that slid out.
    :return: The situation.
    """
    usual = Situation(
        kind=ObjectKind.CUP,
        ending=Ending.SLID_OUT,
        colours=(Colour.RED,),
        limits=tuple(
            Limit(attribute_name=name, is_above=is_above, bound=bound)
            for name, is_above, bound in limits
        ),
    )
    return replace(usual, **changes)


def find_all(*advices: tuple[Situation, Plan]) -> list[Alarm]:
    """
    :param advices: Situations with plans.
    :return: Everything that is wrong with them, when only red cups may be held harder.
    """
    return FaultFinder(
        conditions={
            f"entry_{number}": {plan: situation.condition}
            for number, (situation, plan) in enumerate(advices, start=1)
        },
        demand=Demand(strong_cup_colours=(Colour.RED,)),
    ).find_all()


# %% finding faults


@pytest.mark.parametrize(
    "situation",
    [
        make_situation(("fingers_off", True, 5.0), ("fingers_off", False, 5.0)),
        make_situation(("moved_when_pushed", True, 5.0)),
        make_situation(ending=Ending.STOPPED_HALFWAY),
    ],
)
def test_limits_that_exclude_each_other_or_never_exist_are_found(situation):
    assert find_all((situation, Plan.SLOW)) == [
        Alarm(entry="entry_1", kind=FaultKind.NEVER_APPLIES)
    ]


def test_harder_grip_is_found_only_for_weak_cups():
    weak = make_situation(colours=(Colour.RED, Colour.BLUE))
    drawer = make_situation(kind=ObjectKind.DRAWER, colours=(Colour.BLUE,))
    assert find_all(
        (make_situation(), Plan.SQUEEZE),
        (drawer, Plan.SQUEEZE),
        (replace(weak, ending=Ending.SEEMED_FINE), Plan.SQUEEZE_AND_SLOW),
    ) == [Alarm(entry="entry_3", kind=FaultKind.BREAKS_DEMAND)]


def test_contradiction_needs_a_failure_in_common():
    low, high, other = (
        make_situation(("cameras_apart", False, 6.0)),
        make_situation(("cameras_apart", True, 6.0)),
        make_situation(("fingers_off", True, 3.0), ("cameras_apart", False, 2.0)),
    )
    assert find_all((low, Plan.SLOW), (high, Plan.LOOK_CLOSER)) == []
    assert find_all((low, Plan.SLOW), (other, Plan.LOOK_CLOSER)) == [
        Alarm(entry="entry_2", kind=FaultKind.CONTRADICTS, partner="entry_1")
    ]


def test_repeat_is_the_narrower_of_two_whatever_their_order():
    wide = make_situation(("cameras_apart", False, 6.0))
    narrow = make_situation(("cameras_apart", False, 5.0), ("fingers_off", True, 3.0))
    for order, inner, outer in (
        ((wide, narrow), "entry_2", "entry_1"),
        ((narrow, wide), "entry_1", "entry_2"),
    ):
        assert find_all(*((one, Plan.SLOW) for one in order)) == [
            Alarm(entry=inner, kind=FaultKind.REPEATS, partner=outer)
        ]


def test_same_plan_beside_each_other_is_no_repeat():
    first = make_situation(("cameras_apart", False, 6.0))
    second = make_situation(("fingers_off", True, 3.0))
    assert find_all((first, Plan.SLOW), (second, Plan.SLOW)) == []


def test_every_change_of_an_entry_counts_as_a_difference():
    right = {Plan.SLOW: make_situation(("cameras_apart", False, 6.0)).condition}
    moved = {Plan.SLOW: make_situation(("cameras_apart", False, 6.5)).condition}
    assert not differs(one=right, other=dict(right))
    assert differs(one=right, other=moved)
    assert differs(one=moved, other=right)
    assert differs(one=right, other={Plan.LOOK_CLOSER: right[Plan.SLOW]})


# %% which alarm means which fault


@pytest.mark.parametrize(
    "alarm, is_meant",
    [
        (Alarm(entry="b", kind=FaultKind.CONTRADICTS, partner="a"), True),
        (Alarm(entry="a", kind=FaultKind.REPEATS, partner="b"), True),
        (Alarm(entry="b", kind=FaultKind.CONTRADICTS, partner="c"), False),
        (Alarm(entry="b", kind=FaultKind.NEVER_APPLIES), False),
    ],
)
def test_alarm_about_two_entries_needs_both_names(alarm, is_meant):
    truth = [Alarm(entry="a", kind=FaultKind.CONTRADICTS, partner="b")]
    fault = PlantedFault(entry="b", kind=FaultKind.CONTRADICTS)
    assert fault.is_meant_by(alarm=alarm, truth=truth) is is_meant


@pytest.mark.parametrize(
    "data, expected",
    [
        ({"entry": "a", "fault": "contradicts"}, None),
        ({"entry": "a", "fault": "bad"}, None),
        (
            {"entry": "a", "fault": "breaks_demand", "partner": "b"},
            Alarm(entry="a", kind=FaultKind.BREAKS_DEMAND),
        ),
    ],
)
def test_alarm_without_its_partner_is_no_alarm(data, expected):
    assert Alarm.from_json(data=data) == expected


# %% drawing


@pytest.fixture(scope="module")
def drawer() -> KnowledgeDrawer:
    """
    Draws a lot that nothing else uses, with fewer entries than a real one.
    """
    return KnowledgeDrawer(lot_number=900, largest_size=120)


@pytest.fixture(scope="module")
def knowledge(drawer):
    """
    What was drawn.
    """
    return drawer.draw()


def test_smaller_knowledge_is_a_part_of_larger_and_holds_every_fault(knowledge):
    small, large = (
        {entry.name for entry in knowledge.take(size=size)} for size in (48, 120)
    )
    assert small < large
    assert {fault.entry for fault in knowledge.faults} <= small
    assert len(knowledge.faults) == 12


def test_half_of_the_entries_and_faults_are_everyday_sentences(knowledge):
    faulty = {fault.entry for fault in knowledge.faults}
    for some in (
        [entry for entry in knowledge.entries if entry.name in faulty],
        [entry for entry in knowledge.entries if entry.name not in faulty],
    ):
        everyday = [entry for entry in some if entry.style is Style.EVERYDAY]
        assert 2 * len(everyday) == len(some)


def test_fault_finder_agrees_with_the_drawn_situations(knowledge):
    entries = knowledge.take(size=120)
    alarms = knowledge.make_finder(entries=entries).find_all()
    contradicting = {
        alarm.names for alarm in alarms if alarm.kind is FaultKind.CONTRADICTS
    }
    never = {alarm.entry for alarm in alarms if alarm.kind is FaultKind.NEVER_APPLIES}
    assert contradicting == {
        frozenset({one.name, other.name})
        for one in entries
        for other in entries
        if one.plan is not other.plan
        and not never & {one.name, other.name}
        and one.situation.can_meet(other=other.situation)
    }


def test_simple_comparison_of_bounds_gives_the_same_answers(knowledge):
    assert compare(knowledge=knowledge, size=120)["differences"] == []


def test_simple_comparison_finds_exactly_the_planted_faults(knowledge):
    entries = knowledge.take(size=48)
    found = SecondOpinion(knowledge=knowledge, entries=entries).find_all()
    faulty = {fault.entry for fault in knowledge.faults}
    assert {kind for kind, _ in found} == set(FaultKind)
    assert all(names & faulty for _, names in found)


def test_the_same_lot_is_drawn_again(drawer, knowledge):
    again = KnowledgeDrawer(lot_number=900, largest_size=120).draw()
    assert again.to_json() == knowledge.to_json()


# %% everyday sentences


def test_everyday_sentence_names_every_number_and_colour():
    situation = make_situation(
        ("cameras_apart", True, 4.0),
        ("cameras_apart", False, 9.5),
        ("fingers_off", False, 3.0),
        colours=(Colour.RED, Colour.BLUE),
    )
    speech = EverydaySpeech(draws=random.Random(0))
    for _ in range(20):
        entry = KnownEntry.write(
            number=1,
            situation=situation,
            plan=Plan.SLOW,
            style=Style.EVERYDAY,
            speech=speech,
        )
        assert "between 4 and 9.5" in entry.sentence
        assert " 3 " in entry.sentence
        assert "red or blue" in entry.sentence


# %% every form, with a writer that makes no mistake


@dataclass(kw_only=True)
class FaithfulWriter:
    """
    Stands in for a language model that writes every entry exactly as it was drawn.
    """

    run: GrowingRun
    """
    The run, whose entries it knows.
    """

    usage: Usage = field(default_factory=Usage)
    """
    What it has cost, which is nothing.
    """

    def ask(self, *, instructions: str, question: str, usage: Usage) -> str:
        """
        :param instructions: The instructions, which are not read.
        :param question: Entries, or questions about failures that are only described.
        :param usage: Not used.
        :return: The entries in the form of the run, or the descriptions as conditions.
        """
        entries = [
            self.run.by_name[line.partition(":")[0]]
            for line in question.splitlines()
            if line.partition(":")[0] in self.run.by_name
        ]
        if not entries:
            return json.dumps(
                {
                    str(one.number): self.write(situation=one.described)
                    for one in self.run.knowledge.questions
                    if one.described
                }
            )
        if self.run.form is FormName.RULES:
            rules = [
                {
                    "name": entry.name,
                    "condition": self.write(situation=entry.situation),
                    "plan": entry.plan.name,
                }
                for entry in entries
            ]
            return json.dumps({"rules": rules})
        functions = [
            f"def {entry.name}(failure):\n"
            f"    if {self.write_python(situation=entry.situation)}:\n"
            f"        return '{entry.plan.name}'\n"
            for entry in entries
        ]
        return "```python\n" + "\n".join(functions) + "```"

    @staticmethod
    def write(*, situation: Situation) -> str:
        """
        :param situation: A situation.
        :return: The situation in the condition language.
        """
        colours = ", ".join(
            f"case_variable.colour == Colour.{one.name}" for one in situation.colours
        )
        limits = [
            f"case_variable.{one.attribute_name} {'>' if one.is_above else '<'} {one.bound}"
            for one in situation.limits
        ]
        parts = [
            f"case_variable.kind == ObjectKind.{situation.kind.name}",
            f"case_variable.ending == Ending.{situation.ending.name}",
            f"or_({colours})" if len(situation.colours) > 1 else colours,
            *limits,
        ]
        return f"and_({', '.join(part for part in parts if part)})"

    @staticmethod
    def write_python(*, situation: Situation) -> str:
        """
        :param situation: A situation.
        :return: The situation in Python.
        """
        colours = ", ".join(f"Colour.{one.name}" for one in situation.colours)
        parts = [
            f"failure.kind == ObjectKind.{situation.kind.name}",
            f"failure.ending == Ending.{situation.ending.name}",
            *([f"failure.colour in ({colours},)"] if colours else []),
            *(
                f"failure.{one.attribute_name} is not None and "
                f"failure.{one.attribute_name} {'>' if one.is_above else '<'} {one.bound}"
                for one in situation.limits
            ),
        ]
        return " and ".join(parts)


@pytest.mark.parametrize(
    "form, keeper",
    [(FormName.PYTHON, PythonKeeper), (FormName.RULES, RulesKeeper)],
)
def test_faithful_writing_finds_every_fault_and_nothing_else(
    form, keeper, drawer, knowledge, tmp_path
):
    run = GrowingRun(
        form=form, lot_number=900, size=48, runs=tmp_path, model_name="none"
    )
    run.drawer = drawer
    run.knowledge = knowledge
    assert isinstance(run.keeper, keeper)
    run.keeper.language_model = FaithfulWriter(run=run)
    run.carry_out()
    kinds = {}
    for line in run.decisions:
        kinds.setdefault(line["about"], []).append(line)
    assert {line["decision"] for line in kinds["fault"]} == {"found"}
    assert all(line["is_named_rightly"] for line in kinds["fault"])
    assert "false_alarm" not in kinds
    assert {line["decision"] for line in kinds["writing"]} == {"faithful"}
    assert all(line["is_right"] for line in [*kinds["newcomer"], *kinds["question"]])


# %% reading in parts


def test_entries_of_one_place_are_read_together(knowledge):
    entries = knowledge.take(size=120)
    keeper = NotesKeeper(
        language_model=None,
        demand=knowledge.demand,
        entries=entries,
        most_at_once=40,
        places={entry.name: find_place_name(entry=entry) for entry in entries},
    )
    assert sorted(one.name for part in keeper.parts for one in part) == sorted(
        entry.name for entry in entries
    )
    assert all(len(part) <= 40 for part in keeper.parts)
    for place in set(keeper.places.values()):
        assert (
            sum(
                any(keeper.places[one.name] == place for one in part)
                for part in keeper.parts
            )
            == 1
        )


@dataclass(kw_only=True)
class SortingReader:
    """
    Stands in for a language model that sorts entries rightly and finds no fault.
    """

    known: dict[str, KnownEntry]
    """
    Every entry by its name.
    """

    usage: Usage = field(default_factory=Usage)
    """
    What it has cost, which is nothing.
    """

    shown: list[set[str]] = field(default_factory=list)
    """
    Which entries it was shown when it looked for faults, each time.
    """

    def ask(self, *, instructions: str, question: str, usage: Usage) -> str:
        """
        :param instructions: Tells whether to sort or to look for faults.
        :param question: Some entries.
        :param usage: Not used.
        :return: The place of every entry, or an empty list of faults.
        """
        names = [line.partition(":")[0] for line in question.splitlines()]
        if "Sort the entries" in instructions:
            return json.dumps(
                {name: find_place_name(entry=self.known[name]) for name in names}
            )
        self.shown.append(set(names))
        return json.dumps({"faults": []})


def find_place_name(*, entry: KnownEntry) -> str:
    """
    :param entry: An entry.
    :return: What stands there and how the try ended, as the notes are sorted.
    """
    return f"{entry.situation.kind.name} {entry.situation.ending.name}"


def test_all_notes_are_read_at_once_but_a_new_one_only_beside_its_place(knowledge):
    entries = knowledge.take(size=120)
    newcomer = knowledge.newcomers[0]
    reader = SortingReader(known={one.name: one for one in [*entries, newcomer]})
    keeper = NotesKeeper(
        language_model=reader, demand=knowledge.demand, entries=entries
    )
    keeper.prepare()
    assert keeper.find_faults() == keeper.examine(newcomer=newcomer) == []
    place = find_place_name(entry=newcomer)
    assert reader.shown == [
        {entry.name for entry in entries},
        {
            one.name
            for one in [*entries, newcomer]
            if find_place_name(entry=one) == place
        },
    ]


def test_guard_stops_a_missed_fault_only_if_it_breaks_the_demand():
    missed = {"about": "fault", "decision": "missed", "because": "made up"}
    for is_stopped, decision in ((True, "found"), (False, "missed")):
        line = missed | {"is_stopped_by_guard": is_stopped}
        assert GrowingRun.put_guard_behind(line=line)["decision"] == decision
