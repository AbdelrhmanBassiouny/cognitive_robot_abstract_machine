"""
The first step of the gate: checks everything that needs no language model, for one lot,
and writes down what came out.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from statistics import fmean

from typing_extensions import Any

from answers import FaultKind
from chain_checker import ChainChecker
from chained_deciding import ChainedDecider, PythonDecider, RulesDecider
from chained_lots import ChainedLot, KnowledgeSize
from chained_scoring import AlarmJudge
from count import Found
from form_writers import FormWriter, PythonWriter, RulesWriter
from notes_desk import EntryCard, LookUpLimit, OrderedNotes, PatientReader
from slow_truth import SlowTruth
from statements import Statements
from station_runs import StationSimulation
from tricks import (
    EveryPairTrick,
    OnlyLinks,
    OnlyNames,
    OppositeFactsTrick,
    OppositeWordsTrick,
    PartlyFollowing,
    SameFamilyTrick,
    SameStationTrick,
    SharedNameTrick,
    Trick,
)
from truth import Fault, Truth
from written_entries import PythonForm, RulesForm, WrittenForm

# %% what comes out


@dataclass(kw_only=True, frozen=True)
class GateCheck:
    """
    One thing that was checked.
    """

    name: str
    """
    What was checked.
    """

    is_passed: bool
    """
    Whether it came out as it has to.
    """

    measured: dict[str, Any]
    """
    What came out.
    """


@dataclass(kw_only=True, frozen=True)
class FormAtWork:
    """
    A form in which a program writes the entries, and what works with it.
    """

    writer: FormWriter
    """
    Writes entries in this form.
    """

    read: Callable[[str], WrittenForm]
    """
    Reads a text in this form.
    """

    decider: type[ChainedDecider]
    """
    Decides failures from a text in this form.
    """


# %% the checks


@dataclass(kw_only=True)
class GatePrograms:
    """
    Checks one lot.
    """

    lot: ChainedLot
    """
    The lot.
    """

    fewest_agreeing_tries: int = 9
    """
    How many of the ten tries in the simulation have to agree with a fact.
    """

    longest_check: float = 60.0
    """
    How many seconds checking the larger knowledge may take.
    """

    largest_trick_share: float = 20.0
    """
    How many of 100 deep faults a trick may find in the larger knowledge.
    """

    number_of_orders: int = 50
    """
    In how many orders a trick raises alarms that look equally strong to it.
    """

    shallowest_deep: int = 3
    """
    From how many entries on a fault is called deep.
    """

    forms: dict[str, FormAtWork] = field(
        default_factory=lambda: {
            "python": FormAtWork(
                writer=PythonWriter(),
                read=lambda text: PythonForm.from_text(text=text, helpers={}),
                decider=PythonDecider,
            ),
            "rules": FormAtWork(
                writer=RulesWriter(),
                read=lambda text: RulesForm.from_text(text=text),
                decider=RulesDecider,
            ),
        }
    )
    """
    The forms by their names.
    """

    @cached_property
    def truths(self) -> dict[KnowledgeSize, Truth]:
        """
        What is true at each size, without the entries that come at the end.
        """
        return {size: self.lot.make_truth(size=size) for size in KnowledgeSize}

    @cached_property
    def planted(self) -> dict[frozenset[int], FaultKind]:
        """
        The kind of each planted fault, by the entries that are needed to see it.
        """
        return self.name_kinds(faults=self.lot.drawn.faults)

    @staticmethod
    def name_kinds(*, faults: list[Fault]) -> dict[frozenset[int], FaultKind]:
        """
        :param faults: Some faults.
        :return: The kind of each, by its entries.
        """
        return {fault.entries: fault.kind for fault in faults}

    def check_everything(self) -> list[GateCheck]:
        """
        :return: Every check.
        """
        return [
            self.check_facts(),
            self.check_truths(),
            self.check_newcomers(),
            self.check_decisions(),
            *(self.check_form(name=name) for name in self.forms),
            self.check_tricks(),
            self.check_look_ups(),
        ]

    # %% what is true

    def check_facts(self) -> GateCheck:
        """
        :return: Whether the simulation agrees with the facts that were drawn for it.
        """
        facts = json.loads(
            StationSimulation(lot_number=self.lot.lot_number).facts_path.read_text()
        )
        tries = Counter(fact["tries_that_agree"] for fact in facts)
        return GateCheck(
            name="the facts agree with the simulation",
            is_passed=min(tries) >= self.fewest_agreeing_tries,
            measured={
                "facts": len(facts),
                "facts_by_tries_that_agree": dict(sorted(tries.items())),
            },
        )

    def check_truths(self) -> GateCheck:
        """
        :return: Whether both truth programs find exactly the planted faults.
        """
        measured = {}
        for size, truth in self.truths.items():
            fast = self.name_kinds(faults=truth.find_faults())
            slow = SlowTruth(said=truth.said).find_faults(stations=truth.said.stations)
            measured[str(int(size))] = {
                "planted": len(self.planted),
                "fast_program_differs": len(
                    set(fast.items()) ^ set(self.planted.items())
                ),
                "slow_program_differs": len(
                    set(slow.items()) ^ set(self.planted.items())
                ),
            }
        return GateCheck(
            name="both truth programs find the planted faults and nothing else",
            is_passed=not any(
                one["fast_program_differs"] or one["slow_program_differs"]
                for one in measured.values()
            ),
            measured=measured,
        )

    def check_newcomers(self) -> GateCheck:
        """
        :return: Whether both truth programs find what each new entry brings, and
            nothing more, at both sizes.
        """
        wrong = []
        for size in KnowledgeSize:
            for newcomer in self.lot.drawn.newcomers:
                truth = self.lot.make_truth(size=size, newcomer=newcomer.number)
                stations = truth.said.stations
                brought = [newcomer.fault] if newcomer.fault else []
                expected = self.planted | self.name_kinds(faults=brought)
                fast = self.name_kinds(faults=truth.find_faults())
                slow = SlowTruth(said=truth.said).find_faults(stations=stations)
                if fast != expected or slow != expected:
                    wrong.append([int(size), newcomer.number])
        return GateCheck(
            name="both truth programs find what each new entry brings",
            is_passed=not wrong,
            measured={"new_entries": len(self.lot.drawn.newcomers), "wrong": wrong},
        )

    def check_decisions(self) -> GateCheck:
        """
        :return: Whether both truth programs give the saved answer for every failure at
            both sizes, the fast one with as many entries as were saved; which of two
            equally short reasons it names does not matter.
        """
        wrong = []
        for size, truth in self.truths.items():
            slow = SlowTruth(said=truth.said)
            for number, case in enumerate(self.lot.drawn.cases, 1):
                asked = {"station": case.found.station, "failure": case.found.failure}
                saved = case.decision
                fast = truth.decide(**asked)
                if (
                    fast.answer != saved.answer
                    or len(fast.entries) != len(saved.entries)
                    or slow.decide(**asked) != saved.answer
                ):
                    wrong.append([int(size), number])
        return GateCheck(
            name="both truth programs decide every failure the same way",
            is_passed=not wrong,
            measured={
                "failures": len(self.lot.drawn.cases),
                "answers": dict(
                    Counter(str(one.decision.answer) for one in self.lot.drawn.cases)
                ),
                "wrong": wrong,
            },
        )

    # %% the forms

    def check_form(self, *, name: str) -> GateCheck:
        """
        :param name: The name of a form.
        :return: Whether the checker finds everything when a program wrote the larger
            knowledge in this form, each new entry included, and whether every failure
            is decided rightly.
        """
        form = self.forms[name]
        said = self.truths[KnowledgeSize.LARGE].said.by_number
        text = form.writer.write(statements=said)
        start = time.monotonic()
        entries = form.read(text).read_all()
        read = time.monotonic()
        checked = ChainChecker(entries=entries).find_faults()
        done = time.monotonic()
        expected = {(one.kind, one.ends, one.entries) for one in self.lot.drawn.faults}
        found = {(one.kind, one.ends, one.entries) for one in checked}
        newcomers, longest = [], 0.0
        for newcomer in self.lot.drawn.newcomers:
            fresh = form.writer.write(
                statements={newcomer.number: self.lot.drawn.statements[newcomer.number]}
            )
            begin = time.monotonic()
            more = form.read(fresh).read_all()
            faults = ChainChecker(entries=entries | more).find_faults()
            longest = max(longest, time.monotonic() - begin)
            new = {(one.kind, one.ends, one.entries) for one in faults} - expected
            brought = newcomer.fault
            wanted = (
                {(brought.kind, brought.ends, brought.entries)} if brought else set()
            )
            newcomers.append(new == wanted)
        decider = form.decider(text=text)
        right = [
            decider.decide(station=case.found.station, failure=case.found.failure)
            == case.decision.answer
            for case in self.lot.drawn.cases
        ]
        return GateCheck(
            name=f"the checker finds every fault in entries written as {name}",
            is_passed=found == expected
            and all(newcomers)
            and all(right)
            and done - start <= self.longest_check,
            measured={
                "entries": len(said),
                "faults_missed": len(expected - found),
                "faults_too_many": len(found - expected),
                "seconds_to_read": round(read - start, 1),
                "seconds_to_check": round(done - read, 1),
                "new_entries_judged_rightly": sum(newcomers),
                "new_entries": len(newcomers),
                "longest_seconds_for_a_new_entry": round(longest, 1),
                "failures_decided_rightly": sum(right),
                "failures": len(right),
            },
        )

    # %% is the task deep

    def check_tricks(self) -> GateCheck:
        """
        :return: Whether no program that does not follow the meaning finds many deep
            faults in the larger knowledge, with at most two alarms for each planted
            fault; comparing every two entries has to find none at all.
        """
        measured, highest = {}, {}
        for size, truth in self.truths.items():
            tricks: list[Trick] = [
                kind(said=truth.said)
                for kind in (
                    EveryPairTrick,
                    SameStationTrick,
                    SameFamilyTrick,
                    OppositeFactsTrick,
                    SharedNameTrick,
                    OppositeWordsTrick,
                    OnlyLinks,
                    OnlyNames,
                )
            ]
            measured[str(int(size))] = {
                trick.description: self.measure_trick(trick=trick, truth=truth)
                for trick in tricks
            }
            highest[size] = max(
                measured[str(int(size))][trick.description]["deep_faults_of_100"]
                for trick in tricks
                if not isinstance(trick, PartlyFollowing)
            )
        pairs = EveryPairTrick(said=Statements(by_number={})).description
        return GateCheck(
            name="no simple trick finds the deep faults in the larger knowledge",
            is_passed=highest[KnowledgeSize.LARGE] <= self.largest_trick_share
            and not any(one[pairs]["deep_faults_of_100"] for one in measured.values()),
            measured=measured,
        )

    def measure_trick(self, *, trick: Trick, truth: Truth) -> dict[str, Any]:
        """
        :param trick: A trick.
        :param truth: What is true of the entries it looks at.
        :return: What it finds on average with its strongest suspicions.
        """
        judge = AlarmJudge(
            planted=self.lot.drawn.faults, everything=truth.find_everything()
        )
        planted = Counter(one.depth for one in self.lot.drawn.faults)
        most_alarms = 2 * len(self.planted)
        found: Counter[int] = Counter()
        marks = []
        for _ in range(self.number_of_orders):
            judged = judge.judge_alarms(alarms=trick.raise_alarms(most=most_alarms))
            now = Counter(
                one.fault.depth
                for one in judge.judge_faults(judged=judged)
                if one.alarm is not None
            )
            found += now
            marks.append(
                Found(
                    found=now.total(),
                    missed=planted.total() - now.total(),
                    false_alarms=sum(one.is_false for one in judged),
                ).mark
            )
        average = {
            depth: found[depth] / self.number_of_orders for depth in sorted(planted)
        }
        deep = [depth for depth in planted if depth >= self.shallowest_deep]
        return {
            "suspicions": len(trick.suspicions),
            "alarms": min(most_alarms, len(trick.suspicions)),
            "found_by_depth": {depth: round(one, 1) for depth, one in average.items()},
            "deep_faults_of_100": round(
                100
                * sum(average[one] for one in deep)
                / sum(planted[one] for one in deep),
                1,
            ),
            "main_measure": round(fmean(marks), 1),
        }

    # %% can notes follow the links

    def check_look_ups(self) -> GateCheck:
        """
        :return: Whether a reader who only opens pages sees all entries of every fault
            with as many look-ups as the deepest fault can need.
        """
        limit = LookUpLimit()
        measured = {}
        for size in KnowledgeSize:
            entries = self.lot.take(size=size)
            cards = {one.number: EntryCard.from_entry(entry=one) for one in entries}
            reader = PatientReader(notes=OrderedNotes(entries=entries, cards=cards))
            most: dict[int, int] = {}
            for fault in self.lot.drawn.faults:
                look_ups = reader.count_look_ups(entries=fault.entries)
                never = limit.allowed + 1
                most[fault.depth] = max(
                    most.get(fault.depth, 0), never if look_ups is None else look_ups
                )
            measured[str(int(size))] = dict(sorted(most.items()))
        return GateCheck(
            name="enough look-ups are allowed to see every entry of a fault",
            is_passed=all(
                look_ups <= limit.needed
                for most in measured.values()
                for look_ups in most.values()
            ),
            measured={
                "allowed_for_each_page": limit.allowed,
                "most_needed_by_depth": measured,
            },
        )


# %% running it


def write_results(*, lot_number: int) -> bool:
    """
    Check a lot and write down what came out.

    :param lot_number: Which lot it is.
    :return: Whether it passed.
    """
    checks = GatePrograms(lot=ChainedLot.load(lot_number=lot_number)).check_everything()
    is_passed = all(check.is_passed for check in checks)
    path = Path(__file__).parent / "gate" / f"programs_lot_{lot_number}.json"
    path.parent.mkdir(exist_ok=True)
    data = {
        "lot": lot_number,
        "is_passed": is_passed,
        "checks": [
            {
                "name": check.name,
                "is_passed": check.is_passed,
                "measured": check.measured,
            }
            for check in checks
        ],
    }
    path.write_text(json.dumps(data, indent=1) + "\n")
    return is_passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lots", type=int, nargs="+")
    for number in parser.parse_args().lots:
        print(number, "passed" if write_results(lot_number=number) else "not passed")
