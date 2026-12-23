"""
The plan of ``coraplex_unitree_g1_warehouse_demo``: carry a parcel, here the milk, from
one stack of pallets to another.
"""

from __future__ import annotations

import numpy as np

from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.placing import PlaceAction
from coraplex.robot_plans.actions.core.robot_body import ParkArmsAction
from cramph.composites import Sequence
from experiments.semantic_plan_diff.scene import PlanScene
from giskardpy.motion_statechart.tasks.joint_tasks import JointPositionList, JointState
from krrood_spatial_math.spatial_types import Pose3Dimensional
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.world import World

# %% the steps the plan repeats


def straighten_torso(*, robot: AbstractRobot) -> JointPositionList:
    """
    :param robot: The robot whose torso is straightened.
    :return: The goal driving every torso joint back to zero, so the robot carries the
        parcel upright while it drives.
    """
    return JointPositionList(
        goal_state=JointState.from_mapping(
            mapping={connection: 0.0 for connection in robot.torso.active_connections}
        )
    )


def standing_pose_in_front_of(
    *, pose: Pose3Dimensional, world: World, standing_distance: float = 0.6
) -> Pose2Dimensional:
    """
    :param pose: The pose the robot should approach from its front.
    :param world: The world the pose is expressed in.
    :param standing_distance: How far from the pose the robot stands, in meters.
    :return: The spot on the floor the robot stands at to reach that pose.
    """
    yaw = float(pose.yaw)
    return Pose2Dimensional.from_xy_yaw(
        x=pose.x - standing_distance * np.cos(yaw),
        y=pose.y - standing_distance * np.sin(yaw),
        yaw=yaw,
        reference_frame=world.root,
    )


# %% the plan


def build_plan(*, scene: PlanScene) -> Sequence:
    """
    Carry the parcel from one pallet stack to the other, turning on the spot in between
    so the robot does not walk through the stack it took the parcel from.
    """
    world = scene.world
    robot = scene.robot
    parcel = scene.milk
    source = Pose3Dimensional.from_xyz_rpy(
        x=0.7, y=0.2, z=0.9, reference_frame=world.root
    )
    destination = Pose3Dimensional.from_xyz_rpy(
        x=0.6, y=-1.6, z=0.8, reference_frame=world.root
    )
    turn = -1.57
    return Sequence(
        nodes=[
            ParkArmsAction(arms=robot.all_arms),
            NavigateAction(
                planar_goal_pose=standing_pose_in_front_of(pose=source, world=world)
            ),
            PickUpAction(
                grasp_candidate=GraspCandidate.from_body_origin(graspable=parcel),
                arm=robot.left_arm,
            ),
            ParkArmsAction(arms=robot.all_arms),
            straighten_torso(robot=robot),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    yaw=turn, reference_frame=robot.root
                )
            ),
            NavigateAction(
                planar_goal_pose=standing_pose_in_front_of(
                    pose=destination, world=world
                )
            ),
            PlaceAction(arm=robot.left_arm, graspable=parcel, goal_pose=destination),
            ParkArmsAction(arms=robot.all_arms),
            straighten_torso(robot=robot),
        ]
    )
