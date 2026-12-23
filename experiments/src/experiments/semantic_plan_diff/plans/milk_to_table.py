"""
The plan of ``coraplex_hsr_mujoco_demo``: carry the milk from the counter to the table.
"""

from __future__ import annotations

from coraplex.querying.grasp_closeness import GraspsByCloseness
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.placing import PlaceAction
from coraplex.robot_plans.actions.core.robot_body import MoveTorsoAction, ParkArmsAction
from cramph.composites import Sequence
from experiments.semantic_plan_diff.scene import PlanScene
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import TorsoState

# %% where the robot stands


def standing_pose_facing(
    *, milk_pose: Pose3Dimensional, standing_distance: float = 0.5
) -> Pose2Dimensional:
    """
    :param milk_pose: Where the milk stands or is set down.
    :param standing_distance: How far before the milk the robot's base stands, in meters.
    :return: Where the robot's base stands on the floor, facing the milk.
    """
    return Pose2Dimensional.from_pose(
        pose=(
            milk_pose.to_coordinate_change()
            @ HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=-standing_distance
            )
        ).pose
    )


# %% the plan


def build_plan(*, scene: PlanScene) -> Sequence:
    """
    Raise the torso, park the arms, take the milk from the counter, carry it to the
    table and set it down there.
    """
    world = scene.world
    robot = scene.robot
    milk = scene.milk
    arm = robot.right_arm
    taking_pose = standing_pose_facing(
        milk_pose=Pose3Dimensional.from_xyz_rpy(
            x=0.7, y=0.2, z=0.9, reference_frame=world.root
        )
    )
    target = Pose3Dimensional.from_xyz_rpy(
        x=2.5, y=1.0, z=0.8, reference_frame=world.root
    )
    [grasp] = GraspsByCloseness(
        graspable=milk, standing_position=taking_pose, number_of_grasps=1
    )()
    return Sequence(
        nodes=[
            MoveTorsoAction(torso_state=TorsoState.HIGH),
            ParkArmsAction(arms=robot.all_arms),
            NavigateAction(planar_goal_pose=taking_pose),
            PickUpAction(grasp_candidate=grasp, arm=arm),
            NavigateAction(planar_goal_pose=standing_pose_facing(milk_pose=target)),
            PlaceAction(arm=arm, graspable=milk, goal_pose=target),
            ParkArmsAction(arms=robot.all_arms),
        ]
    )
