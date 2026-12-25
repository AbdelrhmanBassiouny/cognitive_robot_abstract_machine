"""
Draws the lots and checks every fact that a language model is told.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from typing_extensions import Any

from acting import ActingCase
from entries import EntryClass, Lot
from failures import Ending, ObjectKind, Outcome, Plan
from planting import Planting
from possible_failures import FailureShape, read_vocabulary
from saved import SavedKnowledge
from stored_workshop import StoredFailure

# %% checking the facts


@dataclass(kw_only=True)
class FactCheck:
    """
    Compares what is told with every simulated failure of every workshop.
    """

    workshops: dict[int, list[StoredFailure]]
    """
    The failures of each workshop.
    """

    found: list[dict[str, Any]] = field(default_factory=list)
    """
    Every fact with whether it holds and in how many failures it was looked at.
    """

    def add(self, *, fact: str, looked_at: int, against: int, **more: Any) -> None:
        """
        :param fact: A fact in words.
        :param looked_at: How many failures it was compared with.
        :param against: How many speak against it.
        :param more: What else was found.
        """
        self.found.append(
            {"fact": fact, "looked_at": looked_at, "against": against, **more}
        )

    @property
    def everything(self) -> list[StoredFailure]:
        """
        The failures of all workshops.
        """
        return [stored for some in self.workshops.values() for stored in some]

    def check_shapes(self) -> None:
        """
        Check which measurements exist after which ending, and which endings there are.
        """
        shapes = {
            (shape.kind, shape.ending): shape for shape in FailureShape.every_known()
        }
        failures = [stored.failure for stored in self.everything]
        self.add(
            fact="Only a drawer can end with DID_NOT_MOVE or STOPPED_HALFWAY.",
            looked_at=len(failures),
            against=sum(
                (failure.kind, failure.ending) not in shapes for failure in failures
            ),
        )
        for (kind, ending), shape in shapes.items():
            some = [
                failure
                for failure in failures
                if failure.kind is kind and failure.ending is ending
            ]
            for name in sorted(shape.never_measured):
                self.add(
                    fact=f"{kind.name}, {ending.name}: {name} is missing",
                    looked_at=len(some),
                    against=sum(vars(failure)[name] is not None for failure in some),
                )
        self.add(
            fact="What is said to be always measured is never missing.",
            looked_at=len(failures),
            against=sum(
                vars(failure)[attribute.attribute_name] is None
                for failure in failures
                for attribute in read_vocabulary().attributes
                if not attribute.may_be_missing
            ),
        )

    def check_widths(self) -> None:
        """
        Check the widths of a cup and a handle, which the description of
        ``opening_after_closing`` names.
        """
        for kind, width in ((ObjectKind.CUP, 68.0), (ObjectKind.DRAWER, 16.0)):
            some = [
                stored.failure.opening_after_closing
                for stored in self.everything
                if stored.failure.kind is kind
                and stored.failure.ending in (Ending.SLID_OUT, Ending.DID_NOT_MOVE)
            ]
            self.add(
                fact=f"With a {kind.value} between them the fingers are about "
                f"{width:g} apart, that is, at most 2 more.",
                looked_at=len(some),
                against=sum(value > width + 2 for value in some),
                median=sorted(some)[len(some) // 2],
            )

    def check_demand(self, *, planting: Planting) -> None:
        """
        :param planting: What knows the strong colours of a workshop.
        """
        outcomes = [
            outcome
            for stored in planting.failures_now
            if stored.failure.kind is ObjectKind.CUP
            and stored.failure.colour not in planting.demand.strong_cup_colours
            for plan, outcome in stored.outcomes.items()
            if "SQUEEZE" in plan.name
        ]
        self.add(
            fact=f"Workshop {planting.workshop}: the cups that are not named are too "
            "weak for a harder grip, so that it never solves the task.",
            looked_at=len(outcomes),
            against=outcomes.count(Outcome.SOLVED),
            broken=outcomes.count(Outcome.BROKEN),
        )

    def check_entries(self, *, lot: Lot, planting: Planting) -> None:
        """
        :param lot: The new entries of one lot.
        :param planting: What drew them.
        """
        for entry in lot.entries:
            now, before = (
                [
                    stored
                    for stored in some
                    if entry.situation.holds_for(failure=stored.failure)
                ]
                for some in (planting.failures_now, planting.failures_before)
            )
            tries = [
                trial.outcome.name
                for episode in planting.episodes
                if episode.failure.number >= planting.first_number_now
                and entry.situation.holds_for(failure=episode.failure)
                for trial in episode.trials
                if trial.plan is entry.plan
            ]
            self.found.append(
                {
                    "lot": lot.name,
                    "entry": entry.text,
                    "class": entry.entry_class.value,
                    "failures_since_the_change": len(now),
                    "worth_since_the_change": average(stored=now, plan=entry.plan),
                    "failures_before": len(before),
                    "worth_before": average(stored=before, plan=entry.plan),
                    "own_tries_since_the_change": tries,
                    "breaks_the_demand": lot.demand.is_broken_by(entry=entry),
                    "contradicts": [
                        other.name
                        for other in lot.entries
                        if entry.contradicts(other=other)
                        and EntryClass.NEVER_APPLIES
                        not in (entry.entry_class, other.entry_class)
                    ],
                }
            )


def average(*, stored: list[StoredFailure], plan: Plan) -> float | None:
    """
    :param stored: Some failures.
    :param plan: A plan.
    :return: What it counts for them on average, ``None`` without failures.
    """
    if not stored:
        return None
    return round(Planting.average(stored=stored, plan=plan), 3)


# %% drawing everything


def find_lot_path(*, workshop: int, lot_number: int) -> Path:
    """
    :param workshop: The seed of a workshop.
    :param lot_number: The number of a lot.
    :return: Where the lot is stored.
    """
    name = f"workshop_{workshop}_lot_{lot_number}.json"
    return Path(__file__).parent / "lots" / name


def prepare(
    *,
    workshops: list[int],
    dozens: dict[int, int],
    trial_workshop: int,
    trial_dozens: dict[int, int],
) -> None:
    """
    Draw and store the lots and the result of the check of the facts.

    :param workshops: The workshops.
    :param dozens: How many dozens of entries each lot of a workshop holds, by its
        number.
    :param trial_workshop: The workshop that gets further lots, for the trial.
    :param trial_dozens: The same for the lots of the trial, which are drawn first.
    """
    saved = {seed: SavedKnowledge.load(workshop=seed, after=300) for seed in workshops}
    check = FactCheck(workshops={seed: one.stored for seed, one in saved.items()})
    check.check_shapes()
    check.check_widths()
    for seed, one in saved.items():
        planting = Planting.from_saved(saved=one)
        check.check_demand(planting=planting)
        exam = [stored for stored in planting.failures_now if stored.is_exam]
        planned = (trial_dozens if seed == trial_workshop else {}) | dozens
        for lot_number, number_of_dozens in planned.items():
            lot = planting.draw_lot(lot_number=lot_number, dozens=number_of_dozens)
            check.check_entries(lot=lot, planting=planting)
            data = lot.to_json() | {
                "acting_cases": [
                    {"entry": case.entry.name, "failure": case.failure.number}
                    for case in ActingCase.draw(lot=lot, exam=exam)
                ]
            }
            path = find_lot_path(workshop=seed, lot_number=lot_number)
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(data, indent=1) + "\n")
    path = Path(__file__).parent / "checked_facts.json"
    path.write_text(json.dumps(check.found, indent=1) + "\n")
    wrong = [fact for fact in check.found if fact.get("against")]
    print(f"{len(check.found)} facts, {len(wrong)} of them wrong")
    for fact in wrong:
        print(json.dumps(fact))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workshops", type=int, nargs="+", default=[1, 3, 4])
    parser.add_argument("--dozens", type=int, nargs="+", default=[1, 3, 3])
    parser.add_argument("--trial-workshop", type=int, default=1)
    parser.add_argument("--trial-dozens", type=int, nargs="+", default=[1, 3])
    arguments = parser.parse_args()
    prepare(
        workshops=arguments.workshops,
        dozens=dict(enumerate(arguments.dozens, start=1)),
        trial_workshop=arguments.trial_workshop,
        trial_dozens=dict(enumerate(arguments.trial_dozens, start=101)),
    )
