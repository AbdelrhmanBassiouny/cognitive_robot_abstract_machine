"""
Changes every number and every switch a step of the plans can be given, one at a time,
and lists the changes the plan comparison does not report.

Unlike the cases, nobody chose these changes, so they show where the comparison is
silent although the robot may do something else.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from dataclasses import dataclass

from typing_extensions import Any

from coraplex.robot_plans.actions.base import Action
from cramph.composites import Sequence
from experiments.semantic_plan_diff.cases import PlanName
from experiments.semantic_plan_diff.plan_comparison import PlanComparison
from experiments.semantic_plan_diff.scene import PlanScene

# %% one changed parameter


@dataclass(kw_only=True)
class ParameterCheck:
    """
    A step whose value for one parameter is replaced by another one.
    """

    step: Action
    """
    The step.
    """

    parameter: str
    """
    The parameter that is changed.
    """

    new_value: float | bool
    """
    The value it is given.
    """

    scene: PlanScene
    """
    What the step is built for.
    """

    def is_reported(self) -> bool:
        """
        :return: Whether the plan comparison reports the change.
        """
        return bool(
            PlanComparison(
                before=Sequence(nodes=[self._rebuild_step(changed_values={})]),
                after=Sequence(
                    nodes=[
                        self._rebuild_step(
                            changed_values={self.parameter: self.new_value}
                        )
                    ]
                ),
                scene=self.scene,
            )
            .report()
            .changes
        )

    def _rebuild_step(self, *, changed_values: dict[str, Any]) -> Action:
        """
        :param changed_values: The values that differ from those of the step.
        :return: A new step of the same kind.
        """
        return type(self.step)(**(self.step.designator_parameter | changed_values))


# %% the changes of all parameters


@dataclass(kw_only=True)
class SilenceCheck:
    """
    The checks of every parameter of the kinds of step the plans consist of.
    """

    scene: PlanScene
    """
    What the plans are built for.
    """

    number_in_place_of_none: float = 0.123
    """
    What a parameter without a value is given.
    """

    def checks(self) -> Iterator[ParameterCheck]:
        """
        :return: A check for every number, switch and unset value of the first step of
            each kind.
        """
        for step in self._steps_of_every_kind():
            for name, value in step.designator_parameter.items():
                if isinstance(value, bool):
                    new_value = not value
                elif isinstance(value, float):
                    new_value = 1.5 * value + 0.01
                elif value is None:
                    new_value = self.number_in_place_of_none
                else:
                    continue
                yield ParameterCheck(
                    step=step, parameter=name, new_value=new_value, scene=self.scene
                )

    def _steps_of_every_kind(self) -> list[Action]:
        """
        :return: The first action of each kind in the plans.
        """
        steps_by_type: dict[type[Action], Action] = {}
        for plan_name in PlanName:
            plan_module = importlib.import_module(
                f"experiments.semantic_plan_diff.plans.{plan_name}"
            )
            for node in plan_module.build_plan(scene=self.scene).nodes:
                if isinstance(node, Action):
                    steps_by_type.setdefault(type(node), node)
        return list(steps_by_type.values())


# %% running the check


def main() -> None:
    """
    Print every changed parameter and whether the change was reported.
    """
    scene = PlanScene.create_with_objects_on_a_counter()
    for check in SilenceCheck(scene=scene).checks():
        print(
            f"{'reported' if check.is_reported() else 'SILENT'}: "
            f"{type(check.step).__name__}.{check.parameter} = {check.new_value}"
        )


if __name__ == "__main__":
    main()
