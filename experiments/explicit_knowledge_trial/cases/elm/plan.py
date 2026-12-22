"""
A Stretch picks up the milk that stands in front of it.
"""

from __future__ import annotations

from bench import Bench

from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.robot_body import ParkArmsAction
from cramph.composites import Sequence
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.robots.stretch import Stretch
from semantic_digital_twin.semantic_annotations.semantic_annotations import Milk


def run() -> Bench:
    """
    :return: The bench after the plan ran.
    """
    bench = Bench(robot_type=Stretch, watched_bodies=["milk.stl"])
    [milk] = bench.world.get_semantic_annotations_by_type(semantic_annotation_type=Milk)
    bench.put_body(body_name="milk.stl", x=1, y=-2, z=0.6)
    bench.put_robot(stand=(0.2, -2.6), target="milk.stl")
    bench.run(
        plan=Sequence(
            nodes=[
                ParkArmsAction(arms=bench.robot.all_arms),
                NavigateAction(
                    planar_goal_pose=Pose2Dimensional.from_pose(
                        pose=bench.heading(stand=(0.3, -2.4), target="milk.stl")
                    )
                ),
                PickUpAction(grasp_candidate=milk.grasp_candidates()[0], arm=bench.arm),
            ]
        )
    )
    return bench


if __name__ == "__main__":
    run()
