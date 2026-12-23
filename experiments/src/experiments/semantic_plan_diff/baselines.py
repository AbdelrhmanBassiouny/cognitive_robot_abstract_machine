"""
What a plan comparison has to be better than: comparing the text of the source, the
steps at the same position field by field, and the text of a printout.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from itertools import zip_longest

from cramph.composites import Sequence
from experiments.semantic_plan_diff.plan_comparison import PlanDifferenceReporter
from experiments.semantic_plan_diff.plan_step import PlanStep
from experiments.semantic_plan_diff.scene import PlanScene
from experiments.semantic_plan_diff.stated_change import ChangeKind
from experiments.semantic_plan_diff.wording import PlanWording

# %% the comparison field by field


@dataclass(kw_only=True)
class FieldByFieldComparison(PlanDifferenceReporter):
    """
    Compares the steps at the same position, parameter by parameter, down to nested
    steps.
    """

    def _collect_changes(self) -> None:
        self._compare(
            before=PlanStep.from_step(step=self.before),
            after=PlanStep.from_step(step=self.after),
        )

    def _compare(self, *, before: PlanStep, after: PlanStep) -> None:
        """
        :param before: A step.
        :param after: The step of the same kind at the same position.
        """
        self._add_value_changes(before=before, after=after)
        for position, (inner_before, inner_after) in enumerate(
            zip_longest(before.stated_steps, after.stated_steps)
        ):
            if (
                inner_before is not None
                and inner_after is not None
                and inner_before.step_type is inner_after.step_type
            ):
                self._compare(before=inner_before, after=inner_after)
                continue
            position_in_words = (
                f"after {self.wording.step_name(step=before.stated_steps[position - 1])}"
                if 0 < position <= len(before.stated_steps)
                else "at the start"
            )
            if inner_before is not None:
                self._add_step_change(
                    kind=ChangeKind.STEP_REMOVED,
                    step=inner_before,
                    position=position_in_words,
                )
            if inner_after is not None:
                self._add_step_change(
                    kind=ChangeKind.STEP_ADDED,
                    step=inner_after,
                    position=position_in_words,
                )


# %% the comparison of texts


@dataclass(kw_only=True)
class TextDifference:
    """
    The lines that differ between two texts, without the lines around them.
    """

    before: str
    """
    A text.
    """

    after: str
    """
    The text that takes its place.
    """

    @property
    def changed_lines(self) -> list[str]:
        """
        The lines that are only in one of the texts.
        """
        difference = difflib.unified_diff(
            self.before.splitlines(), self.after.splitlines(), lineterm="", n=0
        )
        return [
            line[1:]
            for line in list(difference)[2:]
            if not line.startswith("@@") and line[1:].strip()
        ]

    @property
    def word_count(self) -> int:
        """
        The number of words in the changed lines.
        """
        return sum(len(line.split()) for line in self.changed_lines)


@dataclass(kw_only=True)
class PlanPrintout:
    """
    The steps of a plan as text, one line for each step and each value.
    """

    plan: Sequence
    """
    The plan that is printed.
    """

    scene: PlanScene
    """
    What the plan is built for.
    """

    @property
    def text(self) -> str:
        """
        The printout.
        """
        return "\n".join(
            self._lines_of(step=PlanStep.from_step(step=self.plan), indentation="")
        )

    def _lines_of(self, *, step: PlanStep, indentation: str) -> list[str]:
        """
        :param step: A step.
        :param indentation: What every line starts with.
        :return: The lines about the step and the steps stated for it.
        """
        wording = PlanWording(scene=self.scene)
        lines = [f"{indentation}{step.step_type.__name__}"]
        lines += [
            f"{indentation}  {name}: {wording.describe(value)}"
            for name, value in step.parameters.items()
        ]
        lines += [
            f"{indentation}  where {wording.describe(condition)}"
            for condition in step.conditions
        ]
        return lines + [
            line
            for inner_step in step.stated_steps
            for line in self._lines_of(step=inner_step, indentation=indentation + "  ")
        ]
