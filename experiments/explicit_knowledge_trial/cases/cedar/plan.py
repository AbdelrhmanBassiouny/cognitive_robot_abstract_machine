"""
A PR2 believes the milk is where it last saw it.

Its camera now sees the milk somewhere else, the world is corrected with that detection,
and the robot picks the milk up.
"""

from __future__ import annotations

from bench import Bench

from coraplex.perception import Detection
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.robot_body import ParkArmsAction
from cramph.composites import Sequence
from krrood_spatial_math.spatial_types import Pose3Dimensional
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.semantic_annotations.semantic_annotations import Milk


def run() -> Bench:
    """
    :return: The bench after the plan ran.
    """
    bench = Bench(robot_type=PR2, watched_bodies=["milk.stl"])
    [milk] = bench.world.get_semantic_annotations_by_type(semantic_annotation_type=Milk)
    bench.put_body(body_name="milk.stl", x=1, y=-2, z=0.6)
    bench.put_robot(stand=(0.3, -2.4), target="milk.stl")
    bench.say("last seen: " + bench.state_text())
    seen = Pose3Dimensional.from_xyz_rpy(
        x=0.9, y=-1.85, z=0.75, reference_frame=bench.world.root
    )
    bench.say("camera sees the milk at x=0.900 y=-1.850 z=0.750, in the world frame")
    Detection(semantic_annotation=Milk, pose=seen).apply_to(
        world=bench.world, trust_orientation=False
    )
    bench.world.notify_state_change()
    bench.run(
        plan=Sequence(
            nodes=[
                ParkArmsAction(arms=bench.robot.all_arms),
                PickUpAction(grasp_candidate=milk.grasp_candidates()[0], arm=bench.arm),
            ]
        )
    )
    return bench


if __name__ == "__main__":
    run()
