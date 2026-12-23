"""
Compares the derived purposes, and the rivals nobody has to write anything for, with the
reasons people gave.

Run with ``python -m experiments.plan_intent.evaluation building`` or ``set_aside``.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from coraplex.plans.failure_diagnosis.causal_graph import RunCausalGraph
from cramph.causal_edges import WorldStateEdge
from cramph.node import StatechartNode
from experiments.plan_intent.cases import CaseCollection, ExpectedReason, PlanCase
from experiments.plan_intent.derivation import DerivedPurposes
from experiments.plan_intent.purposes import (
    BringsToPlace,
    KeepsClear,
    PlanStep,
    Purpose,
    ServesLaterStep,
)

# %% what is compared


class Part(StrEnum):
    """
    Which plans are run.
    """

    BUILDING = "building"
    """
    The plans used while building.
    """

    SET_ASIDE = "set_aside"
    """
    The plans set aside.
    """


class Means(StrEnum):
    """
    The ways of finding out why a step is there.
    """

    DERIVED = "with and without, on the way"
    """
    What this experiment tries.
    """

    AT_THE_END = "with and without, at the end"
    """
    Leaving the step out and looking at how the plan ends.
    """

    NOT_COMPARED = "everything touched without"
    """
    Leaving the step out and listing all that happens on the way.
    """

    CAUSAL_GRAPH = "causal graph"
    """
    Which later step reads what the step changed.
    """


# %% scoring


@dataclass(kw_only=True)
class ReasonCheck:
    """
    Whether an answer for one step gives the reason a person gave.
    """

    expected: ExpectedReason | None
    """
    The reason a person gave, None for a step without a purpose.
    """

    most_others: int = 2
    """
    How many other purposes an answer may name.
    """

    def is_right(self, *, purposes: list[Purpose]) -> bool:
        """
        :param purposes: All purposes the answer names for the step.
        :return: Whether the expected one is among them, without too many others.
        """
        if self.expected is None:
            return not purposes
        return (
            any(self._is_expected(purpose=purpose) for purpose in purposes)
            and len(purposes) <= 1 + self.most_others
        )

    def _is_expected(self, *, purpose: Purpose) -> bool:
        """
        :param purpose: One purpose an answer names.
        :return: Whether it is of the expected kind, about the expected later step and
            thing.
        """
        if not isinstance(purpose, self.expected.purpose_type):
            return False
        if (
            isinstance(purpose, ServesLaterStep)
            and purpose.later_step.position != self.expected.later_position
        ):
            return False
        return (
            not isinstance(purpose, KeepsClear)
            or purpose.obstacle.name.name in self.expected.named_bodies
        )


@dataclass(kw_only=True)
class CausalGraphAnswer:
    """
    What the causal graph of a run of the full plan says about its steps.
    """

    derived: DerivedPurposes
    """
    The plan and its run.
    """

    _reading_pairs: set[tuple[int | None, int | None]] = field(init=False, repr=False)
    """
    The positions of a step that changed something and of a step that read it.
    """

    def __post_init__(self) -> None:
        """
        Reads the pairs from the causal graph.
        """
        graph = RunCausalGraph.from_statechart(statechart=self.derived.statechart)
        self._reading_pairs = {
            (
                self._position_of(node=edge.cause.node),
                self._position_of(node=edge.effect.node),
            )
            for edge in graph.edges
            if isinstance(edge, WorldStateEdge)
        }

    def _position_of(self, *, node: StatechartNode) -> int | None:
        """
        :param node: A node of the statechart.
        :return: The position of the step it belongs to, None if it belongs to none.
        """
        ancestors = [node, *node.path]
        return next(
            (step.position for step in self.derived.steps if step.node in ancestors),
            None,
        )

    def later_positions(self, *, step: PlanStep) -> list[int]:
        """
        :param step: A step of the plan.
        :return: The later steps that read what the step changed last.
        """
        return sorted(
            effect
            for cause, effect in self._reading_pairs
            if cause == step.position and effect is not None and effect > cause
        )

    def is_right(self, *, step: PlanStep, expected: ExpectedReason | None) -> bool:
        """
        :param step: A step of the plan.
        :param expected: The reason a person gave.
        :return: Whether an edge leads to the later step the reason names, or none leads
            anywhere if there is no such step.
        """
        later_positions = self.later_positions(step=step)
        if expected is None or expected.purpose_type is BringsToPlace:
            return expected is None and not later_positions
        return expected.later_position in later_positions


# %% reporting


@dataclass(kw_only=True)
class CaseReport:
    """
    The answers for the steps of one plan next to the reasons people gave.
    """

    case: PlanCase
    """
    The plan.
    """

    derived: DerivedPurposes
    """
    What was derived for it.
    """

    @property
    def purposes_by_means(self) -> dict[Means, list[Purpose]]:
        """
        The purposes each means that runs the plan without a step finds.
        """
        return {
            Means.DERIVED: self.derived.purposes,
            Means.AT_THE_END: self.derived.purposes_seen_at_the_end,
            Means.NOT_COMPARED: self.derived.purposes_without_comparing_the_way,
        }

    def right_means(self, *, step: PlanStep) -> set[Means]:
        """
        :param step: A step of the plan.
        :return: The means that give the reason a person gave.
        """
        expected = self.case.expected_reasons[step.position]
        check = ReasonCheck(expected=expected)
        right = {
            means
            for means, purposes in self.purposes_by_means.items()
            if check.is_right(
                purposes=[purpose for purpose in purposes if purpose.step == step]
            )
        }
        if CausalGraphAnswer(derived=self.derived).is_right(
            step=step, expected=expected
        ):
            right.add(Means.CAUSAL_GRAPH)
        return right

    def print_steps(self, *, show: Callable[[str], None] = print) -> None:
        """
        :param show: Shows one line.
        """
        show(
            f"\n{self.case}: the full plan stops at "
            f"{self.derived.full_record.unfinished_position}, "
            f"{self.derived.seconds / len(self.derived.steps):.1f} s per step"
        )
        graph = CausalGraphAnswer(derived=self.derived)
        for step in self.derived.steps:
            right = self.right_means(step=step)
            marks = " ".join("+" if means in right else "-" for means in Means)
            on_the_way = step.position in self.case.positions_about_the_way
            show(f"{marks} {'*' if on_the_way else ' '} {step}")
            for purpose in self.derived.purposes:
                if purpose.step == step:
                    show(f"            {purpose}")
            show(f"            graph: read by {graph.later_positions(step=step)}")


if __name__ == "__main__":
    part = Part(sys.argv[1])
    print("+ or - for:", "; ".join(Means))
    for plan_case in CaseCollection().cases:
        if plan_case.set_aside == (part == Part.SET_ASIDE):
            CaseReport(
                case=plan_case, derived=DerivedPurposes.from_case(case=plan_case)
            ).print_steps()
