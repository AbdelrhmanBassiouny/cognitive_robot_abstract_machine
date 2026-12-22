"""
A Stretch closes a drawer that stands 30 cm open.
"""

from __future__ import annotations

from bench import Bench

from coraplex.robot_plans.actions.core.container import CloseAction
from coraplex.robot_plans.actions.core.navigation import NavigateAction
from coraplex.robot_plans.actions.core.robot_body import (
    MoveTorsoAction,
    ParkArmsAction,
)
from cramph.composites import Sequence
from krrood_spatial_math.spatial_types_2_dimensional import Pose2Dimensional
from semantic_digital_twin.datastructures.definitions import TorsoState
from semantic_digital_twin.robots.stretch import Stretch


def run() -> Bench:
    """
    :return: The bench after the plan ran.
    """
    drawer = "cabinet10_drawer_middle_joint"
    bench = Bench(robot_type=Stretch, watched_joints=[drawer])
    bench.world.get_connection_by_name(name=drawer).position = 0.3
    bench.world.notify_state_change()
    bench.run(
        plan=Sequence(
            nodes=[
                MoveTorsoAction(torso_state=TorsoState.HIGH),
                ParkArmsAction(arms=bench.robot.all_arms),
                NavigateAction(
                    planar_goal_pose=Pose2Dimensional.from_pose(
                        pose=bench.heading(stand=(1.5, 1.85), target="handle_cab10_m")
                    )
                ),
                CloseAction.from_handle(
                    handle=bench.handle(body_name="handle_cab10_m"), arm=bench.arm
                ),
            ]
        )
    )
    return bench


if __name__ == "__main__":
    run()
