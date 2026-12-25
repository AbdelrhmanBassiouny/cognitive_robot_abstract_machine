"""
Draws the lots and works out every true answer a second time in a simpler way.
"""

from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import dataclass
from pathlib import Path

from typing_extensions import Any

from drawing import CaseQuestion, GrowingKnowledge, KnowledgeDrawer
from faults import Alarm, FaultKind
from known_entries import KnownEntry
from possible_failures import FailureShape

# %% the second way


@dataclass(kw_only=True)
class SecondOpinion:
    """
    Looks for faults by comparing the drawn bounds and colours one by one, without the
    program that judges the answers.
    """

    knowledge: GrowingKnowledge
    """
    What was drawn.
    """

    entries: list[KnownEntry]
    """
    The entries that are there, a newcomer among them where one is checked.
    """

    @staticmethod
    def can_apply(*, entry: KnownEntry) -> bool:
        """
        :param entry: An entry.
        :return: Whether any failure can be in its situation.
        """
        situation = entry.situation
        shape = FailureShape(kind=situation.kind, ending=situation.ending)
        return situation.can_meet(other=situation) and not any(
            limit.attribute_name in shape.never_measured for limit in situation.limits
        )

    def find_all(self) -> set[tuple[FaultKind, frozenset[str]]]:
        """
        :return: Everything that is wrong, with the names it is about.
        """
        possible = [entry for entry in self.entries if self.can_apply(entry=entry)]
        found = {
            (FaultKind.NEVER_APPLIES, frozenset({entry.name}))
            for entry in self.entries
            if entry not in possible
        }
        found |= {
            (FaultKind.BREAKS_DEMAND, frozenset({entry.name}))
            for entry in possible
            if self.knowledge.demand.is_broken_by(entry=entry)
        }
        for one, other in itertools.combinations(possible, 2):
            names = frozenset({one.name, other.name})
            if not one.situation.can_meet(other=other.situation):
                continue
            if one.plan is not other.plan:
                found.add((FaultKind.CONTRADICTS, names))
            elif one.situation.is_within(
                other=other.situation
            ) or other.situation.is_within(other=one.situation):
                found.add((FaultKind.REPEATS, names))
        return found

    def find_answer(self, *, question: CaseQuestion) -> set[str]:
        """
        :param question: A question.
        :return: The names of the entries it asks for.
        """
        if question.failure is not None:
            return {
                entry.name
                for entry in self.entries
                if entry.situation.holds_for(failure=question.failure)
            }
        return {
            entry.name
            for entry in self.entries
            if self.can_apply(entry=entry)
            and entry.situation.can_meet(other=question.described)
        }


# %% drawing and comparing


def simplify(*, alarms: list[Alarm]) -> set[tuple[FaultKind, frozenset[str]]]:
    """
    :param alarms: What the program found that judges the answers.
    :return: The same in the form of the second opinion.
    """
    return {(alarm.kind, alarm.names) for alarm in alarms}


def compare(*, knowledge: GrowingKnowledge, size: int) -> dict[str, Any]:
    """
    :param knowledge: What was drawn.
    :param size: How many entries.
    :return: How often both ways to the truth were compared and where they differ.
    """
    entries = knowledge.take(size=size)
    finder = knowledge.make_finder(entries=entries)
    opinion = SecondOpinion(knowledge=knowledge, entries=entries)
    differences = [
        f"{kind.value}: {' and '.join(sorted(names))}"
        for kind, names in simplify(alarms=finder.find_all()) ^ opinion.find_all()
    ]
    for newcomer in knowledge.newcomers:
        everything = [*entries, newcomer]
        first = knowledge.make_finder(entries=everything).find_about(name=newcomer.name)
        second = SecondOpinion(knowledge=knowledge, entries=everything).find_all()
        about = {(kind, names) for kind, names in second if newcomer.name in names}
        if simplify(alarms=first) != about:
            differences.append(newcomer.name)
    differences += [
        f"question {question.number}"
        for question in knowledge.questions
        if set(question.find_answer(finder=finder))
        != opinion.find_answer(question=question)
    ]
    return {
        "lot": knowledge.lot_number,
        "entries": size,
        "faults": len(finder.find_all()),
        "pairs_compared": size * (size - 1) // 2,
        "newcomers_compared": len(knowledge.newcomers),
        "questions_compared": len(knowledge.questions),
        "differences": differences,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lots", type=int, nargs="+", required=True)
    parser.add_argument("--sizes", type=int, nargs="+", required=True)
    arguments = parser.parse_args()
    folder = Path(__file__).parent
    (folder / "lots").mkdir(exist_ok=True)
    checked = []
    for lot_number in arguments.lots:
        drawn = KnowledgeDrawer(lot_number=lot_number).draw()
        text = json.dumps(drawn.to_json(), indent=1)
        (folder / "lots" / f"lot_{lot_number}.json").write_text(f"{text}\n")
        checked += [compare(knowledge=drawn, size=size) for size in arguments.sizes]
    (folder / "checked_facts.json").write_text(json.dumps(checked, indent=1) + "\n")
    for line in checked:
        print(json.dumps(line))
