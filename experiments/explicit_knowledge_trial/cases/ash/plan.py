"""
A PR2 looks for a place from which it can reach the milk on the counter, drives there
and looks at the milk.
"""

from __future__ import annotations

from bench import Bench

from coraplex.locations.locations import ReachabilityLocation
from coraplex.robot_plans.actions.core.navigation import LookAtAction, NavigateAction
from coraplex.robot_plans.actions.core.robot_body import ParkArmsAction
from cramph.composites import Sequence
from semantic_digital_twin.robots.pr2 import PR2


def run() -> Bench:
    """
    :return: The bench after the plan ran.
    """
    bench = Bench(robot_type=PR2, watched_bodies=["milk.stl"])
    milk_pose = bench.world.get_body_by_name(name="milk.stl").global_pose
    stand = next(
        ReachabilityLocation(
            context=bench.context, target_pose=milk_pose, arm=bench.arm
        ).candidates()
    )
    bench.say(
        f"chosen stand: x={float(stand.x):.3f} y={float(stand.y):.3f}"
        f" yaw={float(stand.yaw):.3f} rad"
    )
    bench.run(
        plan=Sequence(
            nodes=[
                ParkArmsAction(arms=bench.robot.all_arms),
                NavigateAction(planar_goal_pose=stand),
                LookAtAction(look_target=milk_pose),
            ]
        )
    )
    return bench


if __name__ == "__main__":
    run()
