"""
A pick-up that leaves its grasp open under a condition, in the style of the pick-ups of
``test_underspecified_designator``.
"""

from __future__ import annotations

from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.robot_body import MoveTorsoAction, ParkArmsAction
from cramph.composites import Sequence
from experiments.semantic_plan_diff.scene import PlanScene
from krrood.entity_query_language.factories import a, variable
from semantic_digital_twin.datastructures.definitions import TorsoState
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate

# %% the plan


def build_plan(*, scene: PlanScene) -> Sequence:
    """
    Take the milk by any grasp around which the open gripper fits.
    """
    robot = scene.robot
    grasp = variable(GraspCandidate, domain=scene.milk.grasp_candidates())
    pick_up = a(PickUpAction)(grasp_candidate=grasp, arm=robot.right_arm).where(
        grasp.width_along_closing_axis <= 0.08
    )
    return Sequence(
        nodes=[
            ParkArmsAction(arms=robot.all_arms),
            MoveTorsoAction(torso_state=TorsoState.HIGH),
            pick_up,
        ]
    )
