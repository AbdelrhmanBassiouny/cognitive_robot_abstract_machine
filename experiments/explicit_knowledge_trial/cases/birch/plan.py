"""
A PR2 picks up the milk and puts it down on a small side table, at a free spot the table
offers for it.
"""

from __future__ import annotations

from bench import Bench

from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.pick_up import PickUpAction
from coraplex.robot_plans.actions.core.placing import PlaceAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveTorsoAction,
    ParkArmsAction,
)
from cramph.composites import Sequence
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import TorsoState
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Milk,
    Table,
)
from semantic_digital_twin.world_description.geometry import Scale


def run() -> Bench:
    """
    :return: The bench after the plan ran.
    """
    bench = Bench(robot_type=PR2, watched_bodies=["milk.stl", "side_table"])
    world = bench.world
    [milk] = world.get_semantic_annotations_by_type(semantic_annotation_type=Milk)
    table = Table.create_with_new_body_in_world(
        name="side_table",
        world=world,
        world_root_T_self=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=1.2, y=-0.6, z=0.36, reference_frame=world.root
        ),
        scale=Scale(x=0.6, y=0.6, z=0.72),
    )
    bench.put_body(body_name="milk.stl", x=1, y=-2, z=0.6)
    bench.put_robot(stand=(0.3, -2.4), target="milk.stl")
    spots = table.sample_points_from_surface(body_to_sample_for=milk)
    spots = [
        world.transform(spatial_object=spot, target_frame=world.root) for spot in spots
    ]
    spot = min(spots, key=lambda point: float(point.x))
    bench.say(
        f"chosen spot: x={float(spot.x):.3f} y={float(spot.y):.3f} z={float(spot.z):.3f}"
    )
    bench.run(
        plan=Sequence(
            nodes=[
                MoveTorsoAction(torso_state=TorsoState.HIGH),
                ParkArmsAction(arms=bench.robot.all_arms),
                PickUpAction(grasp_candidate=milk.grasp_candidates()[0], arm=bench.arm),
                NavigateAction(
                    planar_goal_pose=Pose2Dimensional.from_xy_yaw(
                        x=float(spot.x) - 0.7,
                        y=float(spot.y) - 0.2,
                        reference_frame=world.root,
                    )
                ),
                PlaceAction(
                    arm=bench.arm,
                    graspable=milk,
                    goal_pose=Pose3Dimensional(spot, reference_frame=world.root),
                ),
            ]
        )
    )
    return bench


if __name__ == "__main__":
    run()
