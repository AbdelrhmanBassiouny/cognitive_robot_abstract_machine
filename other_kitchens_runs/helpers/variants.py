"""The one change each test makes, applied to the code as it is."""
from servo_variants import relax_once, no_wind_up, give_way, both_fingers, arm_gives_way, no_drive_back, old_bound_on_the_arm_only
from door_variants import other_starts, door_jams
from contact_detail import every_contact, loose_fingers, smooth_bar
import numpy as np
from experiments.robocasa_atomic_tasks import oven_rack
from experiments.robocasa_atomic_tasks.oven_kitchen import OvenKitchen
from experiments.robocasa_atomic_tasks.robocasa_names import RoboCasaObjectName


def change_every_pull(**changes):
    original = oven_rack.PullTheRackBarAction.create_steps

    def create_steps(self):
        for name, value in changes.items():
            setattr(self, name, value)
        return original(self)

    oven_rack.PullTheRackBarAction.create_steps = create_steps


def no_turn():
    change_every_pull(tilt=np.radians(34))


def base_free():
    change_every_pull(hold_base=False)


def no_tray():
    original = OvenKitchen.put_the_oven_into_its_start_state

    def put(self, *, episode):
        original(self, episode=episode)
        joint = episode.object_body(RoboCasaObjectName.OVEN_TRAY).parent_connection
        origin = joint.origin.to_np().copy()
        origin[:3, 3] = (3.2, -1.2, 0.06)
        from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as Matrix
        joint.origin = Matrix(origin, reference_frame=joint.parent)

    OvenKitchen.put_the_oven_into_its_start_state = put


def apply(names):
    for name in names.split("+"):
        globals()[name]()


# %% round 2: changes to the last stretch and to what the hand is told


def one_free_pull(*, keep_tilt):
    """One pull of the whole rest by the whole body, off the door, instead of the fixed list of pulls and turns."""
    import krrood.symbolic_math  # noqa
    from dataclasses import dataclass
    from cramph.composites import Parallel
    from giskardpy.motion_statechart.tasks.align_planes import AlignPlanes
    from giskardpy.motion_statechart.tasks.cartesian_tasks import CartesianOrientation, CartesianPositionStraight
    from semantic_digital_twin.world_description.kinematic_chain import KinematicChain
    from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as Matrix
    from krrood_spatial_math.spatial_types import Point3Dimensional, Vector3Dimensional

    @dataclass(eq=False, repr=False, kw_only=True)
    class FreePull(oven_rack.HandlesTheOvenRack):
        overshoot: float
        speed: float
        limit: float = 1.0

        def create_steps(self):
            rack = self.handling.rack
            tool = self.handling.arm.end_effector.tool_frame
            out = rack.pull_direction()
            pose = tool.global_pose.to_np().copy()
            target = pose.copy()
            target[:3, 3] += min(rack.travel_left() + self.overshoot, self.limit) * out
            target = Matrix(target, reference_frame=self.world.root).pose
            chain = KinematicChain(root=self.controlled_root, tip=tool)
            bar = np.cross(out, [0.0, 0.0, 1.0])
            turn = (
                CartesianOrientation(kinematic_chain=chain, goal_orientation=target.rotation_matrix)
                if keep_tilt
                else AlignPlanes(
                    kinematic_chain=chain,
                    tip_normal=Vector3Dimensional(*(pose[:3, :3].T @ bar), reference_frame=tool),
                    reference_normal=Vector3Dimensional(*bar, reference_frame=self.world.root),
                )
            )
            return [Parallel(nodes=[CartesianPositionStraight(kinematic_chain=chain, goal_point=target.position, cruise_velocity=self.speed), turn])]

    def pulling_steps(self, *, handling):
        return [
            oven_rack.DeferredGivenUpOnAStall(
                name="take hold of the bar",
                task=oven_rack.TakeHoldOfTheRackBarAction(
                    handling=handling, tilt=self.first_tilt, torso_height=self.torso_height,
                    reach_distance=self.reach_distance, squeeze=self.squeeze),
            ),
            oven_rack.TouchingAllowedAction(
                handling=handling, gripper_may_touch=[self.rack.body],
                steps=[self.until_it_stalls(name="pull freely", step=FreePull(handling=handling, overshoot=self.final_overshoot, speed=self.base_pulling_speed))],
            ),
        ]

    oven_rack.PullTheOvenRackOutAction.pulling_steps = pulling_steps


def whole_body():
    one_free_pull(keep_tilt=True)


def whole_body_free_tilt():
    one_free_pull(keep_tilt=False)


# %% round 2, one old rule put back into the pull that prescribes the bar's path only


def put_back(*, turns=False, strict_tilt=False, stiff_arm=False, door_allowed=False):
    from dataclasses import dataclass
    one_free_pull(keep_tilt=True)
    free = oven_rack.PullTheOvenRackOutAction.pulling_steps

    @dataclass(eq=False, repr=False, kw_only=True)
    class StrictPull(oven_rack.HandlesTheOvenRack):
        """The whole rest at the first tilt, which the hand keeps whatever the robot touches."""
        tilt: float
        overshoot: float
        speed: float

        def create_steps(self):
            rack = self.handling.rack
            target = self.grasp_position() + (rack.travel_left() + self.overshoot) * rack.pull_direction()
            return [oven_rack.MoveTheToolInAStraightLineAction(arm=self.handling.arm, target_pose=self.tool_goal(position=target, tilt=self.tilt), cruise_linear_velocity=self.speed, hold_base=False)]

    def pulling_steps(self, *, handling):
        hold, pulls = free(self, handling=handling)
        if door_allowed:
            pulls.gripper_may_touch.append(self.rack.door)
        bar = lambda **more: oven_rack.PullTheRackBarAction(handling=handling, speed=self.pulling_speed, **more)
        if turns:
            pulls.steps[:0] = [
                self.until_it_stalls(name="pull at the first tilt", step=bar(tilt=self.first_tilt, distance=self.first_pull)),
                self.until_it_stalls(name="turn about the bar to 66 degrees", step=bar(tilt=self.second_tilt, distance=0.0, hold_base=True)),
                self.until_it_stalls(name="turn about the bar to 90 degrees", step=bar(tilt=np.pi / 2, distance=0.0, hold_base=True)),
            ]
        if strict_tilt:
            pulls.steps[:] = [self.until_it_stalls(name="pull strictly", step=StrictPull(handling=handling, tilt=self.first_tilt, overshoot=self.final_overshoot, speed=self.base_pulling_speed))]
        if stiff_arm:
            [free_pull] = [s for s in pulls.steps]
            short = free(self, handling=handling)[1].steps[0]
            step = short.task.nodes[0]
            step.overshoot = 0.0
            step.limit = self.first_pull + self.second_pull + self.third_pull
            pulls.steps[:] = [short, self.until_it_stalls(name="pull the rest with the base", step=oven_rack.PullTheRestWithTheBaseAction(handling=handling, overshoot=self.final_overshoot, speed=self.base_pulling_speed))]
        return [hold, pulls]

    oven_rack.PullTheOvenRackOutAction.pulling_steps = pulling_steps


def path_turns():
    put_back(turns=True)


def path_strict_tilt():
    put_back(strict_tilt=True)


def path_stiff_arm():
    put_back(stiff_arm=True)


def path_door_allowed():
    put_back(door_allowed=True)


# %% round 3, backing away only as far as there is room


def back_away_while_there_is_room():
    """The last step gives way where the robot would touch something, and counts as done once it stalls."""
    from cramph.composites import Parallel
    from giskardpy.motion_statechart.tasks.cartesian_tasks import CartesianOrientation, CartesianPositionStraight
    from giskardpy.motion_statechart.weights import DefaultWeights
    from semantic_digital_twin.world_description.kinematic_chain import KinematicChain
    from krrood_spatial_math.spatial_types import HomogeneousTransformationMatrix3Dimensional as Matrix

    below = DefaultWeights.WEIGHT_BELOW_COLLISION_AVOIDANCE

    def create_steps(self):
        hand = self.handling.arm.end_effector
        pose = hand.tool_frame.global_pose.to_np().copy()
        pose[:3, 3] += self.distance * self.handling.rack.pull_direction()
        goal = Matrix(pose, reference_frame=self.world.root).pose
        chain = KinematicChain(root=self.controlled_root, tip=hand.tool_frame)
        return [Parallel(nodes=[
            self.hold(connections=[*self.arm_joints, *hand.finger_connections, self.torso]),
            CartesianPositionStraight(kinematic_chain=chain, goal_point=goal.position, cruise_velocity=self.speed, weight=below),
            CartesianOrientation(kinematic_chain=chain, goal_orientation=goal.rotation_matrix, weight=below),
        ])]

    oven_rack.BackAwayFromTheOvenAction.create_steps = create_steps
    action = oven_rack.PullTheOvenRackOutAction
    planned = action.create_steps

    def with_a_last_step_that_may_stall(self):
        steps = planned(self)
        letting_go = steps[-1].steps
        letting_go[-1] = self.until_it_stalls(name="back away", step=letting_go[-1].task)
        return steps

    action.create_steps = with_a_last_step_that_may_stall


def path_room():
    one_free_pull(keep_tilt=True)
    back_away_while_there_is_room()


def old_room():
    back_away_while_there_is_room()


def fingers_unbounded():
    from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
    RoboCasaEpisode.bound_finger_set_points = lambda self: None


# %% bounding more than the fingers, with the committed option


def bound_also(*, lift):
    from experiments.robocasa_atomic_tasks.episode import RoboCasaEpisode
    from semantic_digital_twin.world_description.world_entity import PositionServo
    original = RoboCasaEpisode.bound_finger_set_points

    def bound(self):
        original(self)
        sync = self.simulation.synchronizer
        for servo in self.world.actuators:
            if isinstance(servo, PositionServo):
                name = sync.element_names.element_name(entity=servo)
                if lift or "torso" not in name:
                    sync.servos_with_bounded_set_points.add(servo); print("BOUND", name, servo.gains.full_torque_distance, flush=True)

    RoboCasaEpisode.bound_finger_set_points = bound


def arm_bounded():
    bound_also(lift=False)


def arm_and_lift_bounded():
    bound_also(lift=True)
from stand_variants import right_end, left_end, right_end_far, back_to_start


def whole():
    import whole as recorder
    recorder.install()


def kitchen():
    """Runs the chain in the kitchen named by the environment, and records as `whole` does; the code of the jobs is unchanged."""
    import os
    from experiments.robocasa_atomic_tasks.oven_chain import OvenChain
    whole()
    after = OvenChain.__post_init__

    def in_that_kitchen(self):
        after(self)
        self.layout, self.style = int(os.environ["LAYOUT"]), int(os.environ["STYLE"])

    OvenChain.__post_init__ = in_that_kitchen
