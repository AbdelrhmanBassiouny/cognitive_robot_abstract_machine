"""
The plan of ``coraplex_bullet_world_demo``: carry the milk and the bowl onto the table,
leaving open where the robot stands and how it grasps.
"""

from __future__ import annotations

from coraplex.robot_plans.actions.composite.transporting import TransportAction
from coraplex.robot_plans.actions.core.robot_body import MoveTorsoAction, ParkArmsAction
from cramph.composites import Sequence
from experiments.semantic_plan_diff.scene import PlanScene
from krrood_spatial_math.spatial_types import Pose3Dimensional
from semantic_digital_twin.datastructures.definitions import TorsoState

# %% the plan


def build_plan(*, scene: PlanScene) -> Sequence:
    """
    Carry each object to its place on the table.
    """
    world = scene.world
    robot = scene.robot
    context = scene.context
    left_arm = robot.left_arm
    return Sequence(
        nodes=[
            ParkArmsAction(arms=robot.all_arms),
            MoveTorsoAction(torso_state=TorsoState.HIGH),
            TransportAction.from_graspable_by_closest_grasps(
                graspable=scene.milk,
                goal_pose=Pose3Dimensional.from_xyz_rpy(
                    x=2.5, y=1.0, z=0.8, reference_frame=world.root
                ),
                arm=left_arm,
                context=context,
            ),
            TransportAction.from_graspable_by_closest_grasps(
                graspable=scene.bowl,
                goal_pose=Pose3Dimensional.from_xyz_rpy(
                    x=2.5, y=1.4, z=0.75, reference_frame=world.root
                ),
                arm=left_arm,
                context=context,
            ),
        ]
    )
