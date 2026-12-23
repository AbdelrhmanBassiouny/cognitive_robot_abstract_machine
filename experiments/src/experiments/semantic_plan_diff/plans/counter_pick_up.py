"""
The plan of ``coraplex_failure_handling_demo``: walk up to the counter with a closed
gripper and pick up the milk, trying again when that fails.

The demo's own check of the gripper is left out, since it is not part of the library.
"""

from __future__ import annotations

from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveTorsoAction,
    ParkArmsAction,
    SetGripperAction,
)
from cramph.composites import Sequence
from cramph.failure_handling import HandledOnFailure, RetryFailedNode
from experiments.semantic_plan_diff.scene import PlanScene
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import GripperState, TorsoState

# %% the plan


def build_plan(*, scene: PlanScene) -> Sequence:
    """
    Walk up to the counter with a closed gripper and pick up the milk.
    """
    world = scene.world
    robot = scene.robot
    milk = scene.milk
    arm = robot.right_arm
    return Sequence(
        nodes=[
            ParkArmsAction(arms=robot.all_arms),
            MoveTorsoAction(torso_state=TorsoState.HIGH),
            NavigateAction(
                planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                    x=0.1, y=0.3, yaw=0.0, reference_frame=world.root
                )
            ),
            SetGripperAction(
                name="close gripper",
                gripper_configuration=arm.end_effector.default_configuration(
                    state_type=GripperState.CLOSE
                ),
            ),
            HandledOnFailure(
                name="milk is picked up",
                handled_node=PickUpAction(
                    name="pick up milk",
                    grasp_candidate=milk.grasp_candidates()[0],
                    arm=arm,
                ),
                failure_handling_strategy=RetryFailedNode(maximum_attempts=2),
            ),
        ]
    )
