"""
The cases of the experiment: realistic edits to the plans, each with what it means.

The meanings were written before the program under test existed, and are never adjusted to
what it reports.
"""

from __future__ import annotations

import importlib.util
import subprocess
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

from coraplex.robot_plans.actions.composite.carrying import CarryAction
from coraplex.robot_plans.actions.composite.facing import FaceAndLookAtAction
from coraplex.robot_plans.actions.composite.transporting import TransportAction
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.placing import PlaceAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveTorsoAction,
    ParkArmsAction,
)
from cramph.composites import Parallel, Sequence
from cramph.failure_handling import HandledOnFailure
from experiments.semantic_plan_diff.scene import PlanScene
from experiments.semantic_plan_diff.stated_change import (
    ChangedPlace,
    ChangeKind,
    ExpectedChange,
    OrderConsequence,
)

# %% the plans that are changed


class PlanName(StrEnum):
    """
    The plans the cases start from, by the name of their module.
    """

    MILK_TO_TABLE = "milk_to_table"
    """
    See :mod:`experiments.semantic_plan_diff.plans.milk_to_table`.
    """

    COUNTER_PICK_UP = "counter_pick_up"
    """
    See :mod:`experiments.semantic_plan_diff.plans.counter_pick_up`.
    """

    PLACE_SETTING = "place_setting"
    """
    See :mod:`experiments.semantic_plan_diff.plans.place_setting`.
    """

    PALLET_TO_PALLET = "pallet_to_pallet"
    """
    See :mod:`experiments.semantic_plan_diff.plans.pallet_to_pallet`.
    """

    OPEN_GRASP = "open_grasp"
    """
    See :mod:`experiments.semantic_plan_diff.plans.open_grasp`.
    """

    @property
    def source_file(self) -> Path:
        """
        The file the plan is written in.
        """
        return Path(__file__).parent / "plans" / f"{self}.py"


class CaseGroup(StrEnum):
    """
    What a case is used for, by the name of the folder its change is stored in.
    """

    BUILDING = "building"
    """
    Looked at while the program under test is written.
    """

    SET_ASIDE = "set_aside"
    """
    Run once, after the program under test is finished.
    """


# %% a case


@dataclass(kw_only=True)
class PlanChangeCase:
    """
    One edit to the source of a plan, and what it means.
    """

    name: str
    """
    What was edited; also the name of the patch file holding the edit.
    """

    plan: PlanName
    """
    The plan that was edited.
    """

    group: CaseGroup
    """
    What the case is used for.
    """

    expected_changes: list[ExpectedChange] = field(default_factory=list)
    """
    What a report has to state, nothing if the edit does not change the meaning.
    """

    @property
    def patch_file(self) -> Path:
        """
        The file holding the edit.
        """
        return Path(__file__).parent / "changes" / self.group / f"{self.name}.patch"

    @property
    def source_before(self) -> str:
        """
        The source of the plan before the edit.
        """
        return self.plan.source_file.read_text()

    @property
    def source_after(self) -> str:
        """
        The source of the plan after the edit.
        """
        return subprocess.run(
            ["patch", "--silent", "--output=-", self.plan.source_file, self.patch_file],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def build_plan_before(self, *, scene: PlanScene) -> Sequence:
        """
        :param scene: What the plan is built for.
        :return: The plan before the edit.
        """
        return self._build_plan(source=self.source_before, scene=scene)

    def build_plan_after(self, *, scene: PlanScene) -> Sequence:
        """
        :param scene: What the plan is built for.
        :return: The plan after the edit.
        """
        return self._build_plan(source=self.source_after, scene=scene)

    def _build_plan(self, *, source: str, scene: PlanScene) -> Sequence:
        """
        :param source: The source of a module defining ``build_plan``.
        :param scene: What the plan is built for.
        :return: The plan the module builds.
        """
        with TemporaryDirectory() as directory:
            source_file = Path(directory) / f"{self.plan}.py"
            source_file.write_text(source)
            specification = importlib.util.spec_from_file_location(
                name=self.plan, location=source_file
            )
            module: ModuleType = importlib.util.module_from_spec(specification)
            specification.loader.exec_module(module)
        return module.build_plan(scene=scene)


# %% the cases used while building


def cases_used_while_building() -> list[PlanChangeCase]:
    """
    :return: The cases that were looked at while the program under test was written.
    """
    return [
        PlanChangeCase(
            name="other_arm",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(step_type=PickUpAction, parameter="arm"),
                    words=["right arm", "left arm"],
                )
            ],
        ),
        PlanChangeCase(
            name="grasp_from_above",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=PickUpAction, parameter="grasp_candidate"
                    ),
                    words=["from above"],
                )
            ],
        ),
        PlanChangeCase(
            name="last_parking_removed",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_REMOVED,
                    place=ChangedPlace(step_type=ParkArmsAction),
                    words=["park", "place"],
                )
            ],
        ),
        PlanChangeCase(
            name="parking_added_after_pick_up",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_ADDED,
                    place=ChangedPlace(step_type=ParkArmsAction),
                    words=["park", "pick up"],
                )
            ],
        ),
        PlanChangeCase(
            name="torso_raised_after_driving",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_MOVED,
                    place=ChangedPlace(step_type=MoveTorsoAction),
                    words=["torso", "navigate", OrderConsequence.NONE],
                )
            ],
        ),
        PlanChangeCase(
            name="variables_renamed",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
        ),
        PlanChangeCase(
            name="steps_moved_into_a_helper",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
        ),
        PlanChangeCase(
            name="defaults_written_out",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
        ),
        PlanChangeCase(
            name="default_velocity_written_out",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
        ),
        PlanChangeCase(
            name="higher_lift",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=PickUpAction, parameter="retreat_distance"
                    ),
                    words=["0.1", "0.2"],
                )
            ],
        ),
        PlanChangeCase(
            name="parking_before_torso",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_MOVED,
                    place=ChangedPlace(step_type=MoveTorsoAction),
                    words=["torso", "park", OrderConsequence.NONE],
                )
            ],
        ),
        PlanChangeCase(
            name="torso_raised_after_pick_up",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_MOVED,
                    place=ChangedPlace(step_type=MoveTorsoAction),
                    words=["torso", "pick up", OrderConsequence.POSSIBLE],
                )
            ],
        ),
        PlanChangeCase(
            name="milk_set_down_further_along_the_table",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(step_type=PlaceAction, parameter="goal_pose"),
                    words=["1.3"],
                ),
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=NavigateAction, parameter="planar_goal_pose"
                    ),
                    words=["1.3"],
                ),
            ],
        ),
        PlanChangeCase(
            name="driving_and_pick_up_as_one_action",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_ADDED,
                    place=ChangedPlace(step_type=FaceAndLookAtAction),
                    words=["milk"],
                )
            ],
        ),
        PlanChangeCase(
            name="one_more_attempt",
            plan=PlanName.COUNTER_PICK_UP,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=HandledOnFailure, parameter="maximum_attempts"
                    ),
                    words=["2", "3"],
                )
            ],
        ),
        PlanChangeCase(
            name="no_second_attempt",
            plan=PlanName.COUNTER_PICK_UP,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEPS_RELEASED,
                    place=ChangedPlace(step_type=HandledOnFailure),
                    words=["pick up"],
                )
            ],
        ),
        PlanChangeCase(
            name="torso_raised_while_parking",
            plan=PlanName.COUNTER_PICK_UP,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEPS_ENCLOSED,
                    place=ChangedPlace(step_type=Parallel),
                    words=["park", "torso"],
                )
            ],
        ),
        PlanChangeCase(
            name="torso_only_half_up",
            plan=PlanName.COUNTER_PICK_UP,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=MoveTorsoAction, parameter="torso_state"
                    ),
                    words=["high", "mid"],
                )
            ],
        ),
        PlanChangeCase(
            name="step_names_changed",
            plan=PlanName.COUNTER_PICK_UP,
            group=CaseGroup.BUILDING,
        ),
        PlanChangeCase(
            name="milk_set_down_higher",
            plan=PlanName.PLACE_SETTING,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(step_type=PlaceAction, parameter="goal_pose"),
                    words=["0.95"],
                )
            ],
        ),
        PlanChangeCase(
            name="only_the_two_closest_grasps",
            plan=PlanName.PLACE_SETTING,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=PickUpAction, parameter="grasp_candidate"
                    ),
                    words=["grasps", "3", "2"],
                )
            ],
        ),
        PlanChangeCase(
            name="bowl_before_milk",
            plan=PlanName.PLACE_SETTING,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_MOVED,
                    place=ChangedPlace(step_type=TransportAction),
                    words=["bowl", "milk", OrderConsequence.POSSIBLE],
                )
            ],
        ),
        PlanChangeCase(
            name="grasp_condition_tightened",
            plan=PlanName.OPEN_GRASP,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.CONDITION_CHANGED,
                    place=ChangedPlace(step_type=PickUpAction),
                    words=["width", "0.08", "0.07"],
                )
            ],
        ),
        PlanChangeCase(
            name="arm_left_open",
            plan=PlanName.OPEN_GRASP,
            group=CaseGroup.BUILDING,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(step_type=PickUpAction, parameter="arm"),
                    words=["right arm", "left arm"],
                )
            ],
        ),
    ]


# %% the cases set aside


def cases_set_aside() -> list[PlanChangeCase]:
    """
    :return: The cases that were run once, after the program under test was finished.
    """
    return [
        PlanChangeCase(
            name="quarter_turn_written_with_pi",
            plan=PlanName.PALLET_TO_PALLET,
            group=CaseGroup.SET_ASIDE,
        ),
        PlanChangeCase(
            name="turn_on_the_spot_removed",
            plan=PlanName.PALLET_TO_PALLET,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEP_REMOVED,
                    place=ChangedPlace(step_type=NavigateAction),
                    words=["-1.57"],
                )
            ],
        ),
        PlanChangeCase(
            name="torso_helper_inlined",
            plan=PlanName.PALLET_TO_PALLET,
            group=CaseGroup.SET_ASIDE,
        ),
        PlanChangeCase(
            name="only_the_place_uses_the_other_arm",
            plan=PlanName.PALLET_TO_PALLET,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(step_type=PlaceAction, parameter="arm"),
                    words=["left arm", "right arm"],
                )
            ],
        ),
        PlanChangeCase(
            name="half_raised_torso_among_renames",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=MoveTorsoAction, parameter="torso_state"
                    ),
                    words=["high", "mid"],
                )
            ],
        ),
        PlanChangeCase(
            name="short_retreat_and_no_last_parking",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=PlaceAction, parameter="retreat_distance"
                    ),
                    words=["0.1", "0.05"],
                ),
                ExpectedChange(
                    kind=ChangeKind.STEP_REMOVED,
                    place=ChangedPlace(step_type=ParkArmsAction),
                    words=["park", "place"],
                ),
            ],
        ),
        PlanChangeCase(
            name="only_the_free_arm_parked",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(step_type=ParkArmsAction, parameter="arms"),
                    words=["right arm", "left arm"],
                )
            ],
        ),
        PlanChangeCase(
            name="arms_listed_the_other_way_round",
            plan=PlanName.COUNTER_PICK_UP,
            group=CaseGroup.SET_ASIDE,
        ),
        PlanChangeCase(
            name="grasp_condition_said_the_other_way_round",
            plan=PlanName.OPEN_GRASP,
            group=CaseGroup.SET_ASIDE,
        ),
        PlanChangeCase(
            name="milk_grasped_higher",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.PARAMETER_CHANGED,
                    place=ChangedPlace(
                        step_type=PickUpAction, parameter="grasp_candidate"
                    ),
                    words=["0.05"],
                )
            ],
        ),
        PlanChangeCase(
            name="transports_built_in_a_loop",
            plan=PlanName.PLACE_SETTING,
            group=CaseGroup.SET_ASIDE,
        ),
        PlanChangeCase(
            name="driving_and_place_as_one_action",
            plan=PlanName.MILK_TO_TABLE,
            group=CaseGroup.SET_ASIDE,
            expected_changes=[
                ExpectedChange(
                    kind=ChangeKind.STEPS_ENCLOSED,
                    place=ChangedPlace(step_type=CarryAction),
                    words=["navigate"],
                ),
                ExpectedChange(
                    kind=ChangeKind.STEP_ADDED,
                    place=ChangedPlace(step_type=FaceAndLookAtAction),
                    words=["2.5"],
                ),
            ],
        ),
    ]
