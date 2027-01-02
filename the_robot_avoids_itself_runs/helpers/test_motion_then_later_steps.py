"""Does the 5 s watch end an action with one ordinary motion first and steps chosen later after it?
Copy next to test_underspecified_designator.py in test/coraplex_test/test_designator of a checkout of #784 to run it."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import timedelta
from giskardpy.motion_statechart.monitors.progress_monitors import Stalled
from giskardpy.motion_statechart.tasks.cartesian_tasks import CartesianPose
from krrood.entity_query_language.factories import a
from cramph.data_types import LifeCycleValue
from cramph.monitors import CountSimulationTimeSeconds
from cramph.node import StatechartNode
from coraplex.plans.underspecified import StatementNode
from coraplex.robot_plans.actions.base import SequentialAction
from krrood_spatial_math.spatial_types import Pose3Dimensional
from semantic_digital_twin.world_description.kinematic_chain import KinematicChain
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.world_description.world_entity import Body
from ...plan_running import robot_extensions, run_plan
from .test_underspecified_designator import WaitingAction


@dataclass(eq=False, repr=False, kw_only=True)
class MotionThenLaterSteps(SequentialAction):
    base: Body
    waiting_times: tuple[timedelta, ...]

    def create_steps(self):
        root = self.base._world.root
        motion = CartesianPose(kinematic_chain=KinematicChain(root=root, tip=self.base), goal_pose=Pose3Dimensional.from_xyz_rpy(x=-0.3, reference_frame=root))
        return [motion, *[a(WaitingAction)(waiting_time=w) for w in self.waiting_times]]


def test_it(cylinder_bot_world):
    world = cylinder_bot_world
    [robot] = world.get_semantic_annotations_by_type(semantic_annotation_type=AbstractRobot)
    seconds = timedelta(seconds=4)
    plan = StatementNode(statement=a(MotionThenLaterSteps)(base=robot.root, waiting_times=(seconds, seconds)))
    executor = run_plan(plan, robot_extensions(robot))
    for node in executor.statechart.nodes:
        if isinstance(node, Stalled):
            print("WATCH", type(node.monitored_node).__name__, [type(t).__name__ for t in node.monitored_tasks], node.life_cycle_state)
    print("TIME", executor.time)
    assert plan.life_cycle_state == LifeCycleValue.SUCCEEDED
