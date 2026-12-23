"""
Tests of the comparison of two plans by what they mean.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pytest

from coraplex.querying.grasp_closeness import GraspsByCloseness
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.robot_body import MoveTorsoAction, ParkArmsAction
from cramph.composites import Sequence
from cramph.node import StatechartNode
from experiments.semantic_plan_diff.baselines import FieldByFieldComparison
from experiments.semantic_plan_diff.cases import (
    PlanChangeCase,
    cases_set_aside,
    cases_used_while_building,
)
from experiments.semantic_plan_diff.plan_comparison import PlanComparison
from experiments.semantic_plan_diff.scene import PlanScene
from experiments.semantic_plan_diff.stated_change import (
    ChangedPlace,
    ChangeKind,
    ExpectedChange,
    PlanReport,
    StatedChange,
)
from experiments.semantic_plan_diff.value_comparison import ValueComparison
from krrood.entity_query_language.backends import (
    EntityQueryLanguageGenerativeBackend,
)
from krrood.entity_query_language.factories import a, variable, variable_from
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import TorsoState

# %% fixtures and helpers


@pytest.fixture(scope="module")
def scene() -> PlanScene:
    """
    :return: The scene every plan of these tests is built for.
    """
    return PlanScene.create_with_objects_on_a_counter()


def kinds_reported(*, before: Sequence, after: Sequence, scene: PlanScene) -> Counter:
    """
    :param before: A plan.
    :param after: Another plan.
    :param scene: What both are built for.
    :return: How often each kind of change is reported between them.
    """
    report = PlanComparison(before=before, after=after, scene=scene).report()
    return Counter(change.kind for change in report.changes)


# %% equal values


def test_poses_closer_than_the_tolerance_are_equal(scene: PlanScene) -> None:
    pose, nearly_the_same, another = (
        Pose3Dimensional.from_xyz_rpy(x=x, reference_frame=scene.world.root)
        for x in (1.0, 1.0001, 1.01)
    )
    comparison = ValueComparison()

    assert comparison.are_equal(before=pose, after=nearly_the_same)
    assert not comparison.are_equal(before=pose, after=another)


def test_poses_in_different_frames_differ(scene: PlanScene) -> None:
    in_the_world = Pose2Dimensional.from_xy_yaw(reference_frame=scene.world.root)
    in_the_robot = Pose2Dimensional.from_xy_yaw(reference_frame=scene.robot.root)

    assert not ValueComparison().are_equal(before=in_the_world, after=in_the_robot)


def test_open_choices_are_equal_when_their_domains_are(scene: PlanScene) -> None:
    arms = scene.robot.all_arms
    arm_type = type(arms[0])
    comparison = ValueComparison()

    assert comparison.are_equal(
        before=variable(arm_type, domain=arms), after=variable(arm_type, domain=arms)
    )
    assert not comparison.are_equal(
        before=variable(arm_type, domain=arms),
        after=variable(arm_type, domain=arms[:1]),
    )


# %% changes of a plan


def test_same_plan_is_reported_as_unchanged(scene: PlanScene) -> None:
    plans = [
        Sequence(nodes=[ParkArmsAction(arms=scene.robot.all_arms)]) for _ in range(2)
    ]

    assert not kinds_reported(before=plans[0], after=plans[1], scene=scene)


def test_removed_step_does_not_disturb_the_steps_after_it(scene: PlanScene) -> None:
    def steps() -> list[StatechartNode]:
        return [
            MoveTorsoAction(torso_state=TorsoState.HIGH),
            ParkArmsAction(arms=scene.robot.all_arms),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    x=1.0, reference_frame=scene.world.root
                )
            ),
        ]

    before, after = Sequence(nodes=steps()), Sequence(nodes=steps()[1:])

    assert kinds_reported(before=before, after=after, scene=scene) == {
        ChangeKind.STEP_REMOVED: 1
    }


# %% scoring


def test_report_stating_too_much_does_not_have_the_right_meaning() -> None:
    place = ChangedPlace(step_type=ParkArmsAction)
    stated = StatedChange(
        kind=ChangeKind.STEP_ADDED, places=[place], sentence="Added: park arms"
    )
    expected = ExpectedChange(
        kind=ChangeKind.STEP_ADDED, place=place, words=["park arms"]
    )

    assert PlanReport(changes=[stated]).states_exactly(expected_changes=[expected])
    assert not PlanReport(changes=[stated, stated]).states_exactly(
        expected_changes=[expected]
    )
    assert not PlanReport(changes=[]).states_exactly(expected_changes=[expected])


# %% the cases of the experiment


@pytest.mark.parametrize(
    "case",
    cases_used_while_building() + cases_set_aside(),
    ids=lambda case: case.name,
)
def test_case_is_reported_with_its_meaning(
    case: PlanChangeCase, scene: PlanScene
) -> None:
    report = PlanComparison(
        before=case.build_plan_before(scene=scene),
        after=case.build_plan_after(scene=scene),
        scene=scene,
    ).report()

    assert report.states_exactly(expected_changes=case.expected_changes), report.text


# %% two runs of one plan


def plan_as_decided_in_a_run(*, scene: PlanScene, robot_yaw: float) -> Sequence:
    """
    :param scene: What the plan is built for.
    :param robot_yaw: How far the robot is turned when the grasp is decided, in radians.
    :return: The plan taking the milk by the grasp closest to the robot, with that grasp
        decided.
    """
    scene.robot.root.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=0.7 - 0.7 * np.cos(robot_yaw),
            y=0.2 - 0.7 * np.sin(robot_yaw),
            yaw=robot_yaw,
            reference_frame=scene.world.root,
        )
    )
    where_the_robot_stands = variable(
        Pose2Dimensional, domain=[Pose2Dimensional(reference_frame=scene.robot.root)]
    )
    pick_up = a(PickUpAction)(
        grasp_candidate=variable_from(
            GraspsByCloseness(
                graspable=scene.milk, standing_position=where_the_robot_stands
            )
        ),
        arm=scene.robot.right_arm,
    )
    decided = next(
        iter(EntityQueryLanguageGenerativeBackend().evaluate(expression=pick_up))
    )
    return Sequence(nodes=[ParkArmsAction(arms=scene.robot.all_arms), decided])


@pytest.mark.parametrize(
    ("robot_yaw", "expected_kinds"),
    [
        (0.0, {}),
        (0.05, {}),
        (np.pi / 6, {ChangeKind.PARAMETER_CHANGED: 1}),
        (np.pi / 2, {ChangeKind.PARAMETER_CHANGED: 1}),
    ],
)
def test_run_deciding_on_another_grasp_is_reported(
    robot_yaw: float, expected_kinds: dict[ChangeKind, int]
) -> None:
    scene = PlanScene.create_with_objects_on_a_counter()
    first_run = plan_as_decided_in_a_run(scene=scene, robot_yaw=0.0)
    second_run = plan_as_decided_in_a_run(scene=scene, robot_yaw=robot_yaw)

    assert (
        kinds_reported(before=first_run, after=second_run, scene=scene)
        == expected_kinds
    )


# %% the comparison by position


def test_field_by_field_comparison_loses_its_place_after_a_removed_step(
    scene: PlanScene,
) -> None:
    arms = scene.robot.all_arms
    before = Sequence(
        nodes=[
            MoveTorsoAction(torso_state=TorsoState.HIGH),
            ParkArmsAction(arms=arms),
            MoveTorsoAction(torso_state=TorsoState.LOW),
        ]
    )
    after = Sequence(
        nodes=[
            ParkArmsAction(arms=arms),
            MoveTorsoAction(torso_state=TorsoState.LOW),
        ]
    )

    report = FieldByFieldComparison(before=before, after=after, scene=scene).report()

    assert len(report.changes) > 1
