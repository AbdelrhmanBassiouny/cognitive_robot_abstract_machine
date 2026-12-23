"""
Scores the plan comparison and the baselines on the cases of the experiment.
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from statistics import median

from typing_extensions import Self

from experiments.semantic_plan_diff.baselines import (
    FieldByFieldComparison,
    PlanPrintout,
    TextDifference,
)
from experiments.semantic_plan_diff.cases import (
    CaseGroup,
    PlanChangeCase,
    cases_set_aside,
    cases_used_while_building,
)
from experiments.semantic_plan_diff.plan_comparison import PlanComparison
from experiments.semantic_plan_diff.scene import PlanScene
from experiments.semantic_plan_diff.stated_change import PlanReport

# %% the result of one case


@dataclass(kw_only=True)
class CaseResult:
    """
    What every comparison says about one case.
    """

    case: PlanChangeCase
    """
    The case.
    """

    report: PlanReport
    """
    What the comparison under test reports.
    """

    field_by_field_report: PlanReport
    """
    What comparing the steps at the same position reports.
    """

    source_difference: TextDifference
    """
    The text difference of the sources.
    """

    printout_difference: TextDifference
    """
    The text difference of the printed plans.
    """

    seconds: float
    """
    How long the comparison under test took, without building the plans.
    """

    @classmethod
    def from_case(cls, *, case: PlanChangeCase, scene: PlanScene) -> Self:
        """
        :param case: A case.
        :param scene: What its plans are built for.
        :return: The result of running every comparison on it.
        """
        printouts = [
            PlanPrintout(plan=plan, scene=scene).text
            for plan in (
                case.build_plan_before(scene=scene),
                case.build_plan_after(scene=scene),
            )
        ]
        field_by_field_report = FieldByFieldComparison(
            before=case.build_plan_before(scene=scene),
            after=case.build_plan_after(scene=scene),
            scene=scene,
        ).report()
        comparison = PlanComparison(
            before=case.build_plan_before(scene=scene),
            after=case.build_plan_after(scene=scene),
            scene=scene,
        )
        start = time.perf_counter()
        report = comparison.report()
        return cls(
            case=case,
            seconds=time.perf_counter() - start,
            report=report,
            field_by_field_report=field_by_field_report,
            source_difference=TextDifference(
                before=case.source_before, after=case.source_after
            ),
            printout_difference=TextDifference(before=printouts[0], after=printouts[1]),
        )

    @property
    def changes_the_meaning(self) -> bool:
        """
        Whether the edit of the case means anything.
        """
        return bool(self.case.expected_changes)

    @property
    def is_right(self) -> bool:
        """
        Whether the comparison under test reports exactly what the edit means.
        """
        return self.report.states_exactly(expected_changes=self.case.expected_changes)

    @property
    def is_right_field_by_field(self) -> bool:
        """
        Whether comparing the steps at the same position does.
        """
        return self.field_by_field_report.states_exactly(
            expected_changes=self.case.expected_changes
        )

    @property
    def misses_a_change(self) -> bool:
        """
        Whether a change in meaning is reported as none.
        """
        return self.changes_the_meaning and not self.report.changes

    @property
    def share_of_words(self) -> float:
        """
        The words of the report for each word in the changed lines of the source.
        """
        return len(self.report.text.split()) / self.source_difference.word_count

    @property
    def text(self) -> str:
        """
        The result as a line for each comparison.
        """
        return "\n".join(
            [
                f"## {self.case.name}: {'right' if self.is_right else 'WRONG'}, "
                f"field by field "
                f"{'right' if self.is_right_field_by_field else 'wrong'}, "
                f"{len(self.report.text.split())} words, "
                f"source {self.source_difference.word_count}, "
                f"printout {self.printout_difference.word_count}, "
                f"field by field {len(self.field_by_field_report.text.split())}, "
                f"{self.seconds:.2f} s",
                self.report.text or "(no change in meaning)",
            ]
        )


# %% the result of all cases


@dataclass(kw_only=True)
class EvaluationSummary:
    """
    The scores over some cases.
    """

    results: list[CaseResult]
    """
    The results of the cases.
    """

    @property
    def text(self) -> str:
        """
        The scores, one on each line.
        """
        changing = [result for result in self.results if result.changes_the_meaning]
        unchanged = [
            result for result in self.results if not result.changes_the_meaning
        ]
        right = [result for result in self.results if result.is_right]
        right_field_by_field = [
            result for result in self.results if result.is_right_field_by_field
        ]
        seconds = [result.seconds for result in self.results]
        return "\n".join(
            [
                f"cases: {len(self.results)}, {len(changing)} change the meaning",
                f"right: {len(right)}, of these without a change in meaning: "
                f"{len([one for one in right if not one.changes_the_meaning])}",
                f"right field by field: {len(right_field_by_field)}, of these without "
                f"a change in meaning: "
                f"{len([one for one in right_field_by_field if not one.changes_the_meaning])}",
                f"changes missed: {len([one for one in changing if one.misses_a_change])}",
                f"empty text difference of the source without a change in meaning: "
                f"{len([one for one in unchanged if not one.source_difference.changed_lines])}",
                f"empty text difference of the printout without a change in meaning: "
                f"{len([one for one in unchanged if not one.printout_difference.changed_lines])}",
                f"empty text difference of the printout despite a change in meaning: "
                f"{len([one for one in changing if not one.printout_difference.changed_lines])}",
                f"words for each word of the source difference, median: "
                f"{median(one.share_of_words for one in changing):.2f}",
                f"words of the printout difference for each word of the source "
                f"difference, median: "
                f"{median(one.printout_difference.word_count / one.source_difference.word_count for one in changing):.2f}",
                f"seconds, median and most: {median(seconds):.2f}, {max(seconds):.2f}",
            ]
        )


# %% running the evaluation


def main() -> None:
    """
    Print the result of every case of a group, and the scores over all of them.
    """
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument(
        "group", type=CaseGroup, choices=list(CaseGroup), help="the cases to run"
    )
    group = parser.parse_args().group
    cases = (
        cases_used_while_building()
        if group is CaseGroup.BUILDING
        else cases_set_aside()
    )
    scene = PlanScene.create_with_objects_on_a_counter()
    results = [CaseResult.from_case(case=case, scene=scene) for case in cases]
    for result in results:
        print(result.text)
    print(EvaluationSummary(results=results).text)


if __name__ == "__main__":
    main()
