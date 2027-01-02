"""
The robots that perform RoboCasa's atomic tasks: RoboCasa's own PandaOmron as robosuite
describes it, and choosing between it and the PR2.
"""

from __future__ import annotations

from xml.etree import ElementTree

import mujoco
import numpy as np
import pytest
from robosuite.models.bases import OmronMobileBase
from robosuite.models.robots import create_robot

from experiments.robocasa_atomic_tasks.panda_omron import (
    PandaOmron,
    PandaOmronBody,
    PandaOmronDescription,
    PandaOmronGripper,
    PandaOmronJoint,
    RobosuiteModelName,
)
from experiments.robocasa_atomic_tasks.skills import StandAction
from experiments.robocasa_atomic_tasks.robots import (
    PandaOmronRobot,
    PR2Robot,
    RobotModel,
)
from experiments.robocasa_atomic_tasks.stands import RobotClearance
from semantic_digital_twin.adapters.mjcf import MJCFParser
from semantic_digital_twin.collision_checking.collision_matrix import CollisionCheck
from semantic_digital_twin.collision_checking.collision_rules import (
    AllowCollisionBetweenFingers,
)
from semantic_digital_twin.datastructures.definitions import (
    GripperState,
    StaticJointState,
)
from semantic_digital_twin.robots.pr2 import PR2
from semantic_digital_twin.robots.robot_parts import ServoedRobotPart
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connection_properties import ServoGains
from semantic_digital_twin.world_description.connections import OmniDrive
from semantic_digital_twin.world_description.degree_of_freedom import DegreeOfFreedom
from semantic_digital_twin.world_description.world_entity import PositionServo

# %% fixtures


@pytest.fixture(scope="module")
def panda_omron_document() -> ElementTree.Element:
    """
    The MJCF the PandaOmron is read from.
    """
    return ElementTree.fromstring(PandaOmronDescription().document())


# %% the PandaOmron's description


def test_the_arm_moves_on_the_seven_panda_joints(panda_omron):
    [arm] = panda_omron.all_arms

    assert [connection.name.name for connection in arm.active_connections] == list(
        PandaOmronJoint.arm()
    )


def test_the_lift_travels_as_far_as_robosuite_lets_it(
    panda_omron, panda_omron_document
):
    [lift_joint] = [
        joint
        for joint in panda_omron_document.iter("joint")
        if joint.get("name") == PandaOmronJoint.LIFT
    ]
    lower, upper = map(float, lift_joint.get("range").split())

    lift = panda_omron._world.get_connection_by_name(name=PandaOmronJoint.LIFT)

    assert (lift.dof.limits.lower.position, lift.dof.limits.upper.position) == (
        lower,
        upper,
    )


def test_the_base_has_no_joints_of_its_own(panda_omron, panda_omron_document):
    joint_names = {joint.get("name") for joint in panda_omron_document.iter("joint")}

    assert joint_names.isdisjoint(PandaOmronJoint.base_motion())


def test_the_fingers_part_along_the_closing_axis(panda_omron):
    world = panda_omron._world
    [arm] = panda_omron.all_arms
    gripper = arm.end_effector
    closed = gripper.get_joint_state_by_type(state_type=GripperState.CLOSE)
    opened = gripper.get_joint_state_by_type(state_type=GripperState.OPEN)
    left_tip, right_tip = (finger.tip for finger in gripper.fingers)

    def separation() -> np.ndarray:
        return (
            world.compute_forward_kinematics_np(root=gripper.tool_frame, tip=left_tip)[
                :3, 3
            ]
            - world.compute_forward_kinematics_np(
                root=gripper.tool_frame, tip=right_tip
            )[:3, 3]
        )

    with world.reset_state_context():
        closed.apply_to(world=world)
        closed_separation = separation()
        opened.apply_to(world=world)
        opening = separation() - closed_separation

    closing_axis = gripper.closing_axis.to_np()[:3]
    np.testing.assert_allclose(np.cross(opening, closing_axis), np.zeros(3), atol=1e-9)
    assert np.linalg.norm(opening) == pytest.approx(2 * gripper.open_finger_travel)


def test_the_finger_links_reach_past_the_grasp_as_far_as_their_meshes(panda_omron):
    world = panda_omron._world
    [arm] = panda_omron.all_arms
    gripper = arm.end_effector
    approach_axis = gripper.approach_axis.to_np()[:3]
    finger_bodies = [connection.child for connection in gripper.finger_connections] + [
        finger.tip for finger in gripper.fingers
    ]

    with world.reset_state_context():
        gripper.get_joint_state_by_type(state_type=GripperState.CLOSE).apply_to(
            world=world
        )
        grasp = gripper.tool_P_grasp_when_closed.to_np()[:3] @ approach_axis
        furthest = max(
            float(
                np.max(
                    (
                        np.asarray(shape.mesh.vertices) @ tool_T_shape[:3, :3].T
                        + tool_T_shape[:3, 3]
                    )
                    @ approach_axis
                )
            )
            for body in finger_bodies
            for shape in body.collision.shapes
            for tool_T_shape in [
                world.compute_forward_kinematics_np(
                    root=gripper.tool_frame, tip=shape.origin.reference_frame
                )
                @ shape.origin.to_np()
            ]
        )

    assert gripper.finger_links_reach_beyond_the_grasp == pytest.approx(
        furthest - grasp, abs=1e-6
    )


def test_the_base_is_as_large_as_its_wheeled_chassis(panda_omron):
    world = panda_omron._world
    chassis = world.get_body_by_name(name=PandaOmronBody.WHEELED_BASE)
    chassis_box = chassis.collision.bounding_box_collection_in_frame(
        reference_frame=world.root
    ).bounding_box()

    base_box = panda_omron.mobile_base.bounding_box

    np.testing.assert_allclose(
        [base_box.min_x, base_box.min_y, base_box.max_x, base_box.max_y],
        [chassis_box.min_x, chassis_box.min_y, chassis_box.max_x, chassis_box.max_y],
    )


# %% the PandaOmron's servos


def servo_gains_by_degree_of_freedom(world: World) -> dict[DegreeOfFreedom, ServoGains]:
    """
    :param world: A world with a robot in it.
    :return: The gains of the position servo driving each degree of freedom.
    """
    return {
        degree_of_freedom: actuator.gains
        for actuator in world.actuators
        if isinstance(actuator, PositionServo)
        for degree_of_freedom in actuator.dofs
    }


def test_every_position_servo_of_the_panda_omron_is_the_drive_of_one_of_its_parts(
    panda_omron,
):
    world = panda_omron._world
    description = MJCFParser.from_xml_string(
        xml_string=PandaOmronDescription().document()
    ).create_world()
    gains_by_degree_of_freedom = servo_gains_by_degree_of_freedom(world)

    driven: set[DegreeOfFreedom] = set()
    for part in world.get_semantic_annotations_by_type(
        semantic_annotation_type=ServoedRobotPart
    ):
        for joint_name, drive in part.drive_of_each_joint.items():
            connection = world.get_connection_by_name(name=joint_name)
            described = description.get_connection_by_name(name=joint_name)
            assert gains_by_degree_of_freedom[connection.raw_dof] == drive.gains
            assert connection.dynamics == drive.servo_for(connection=described).dynamics
            driven.add(connection.raw_dof)

    assert driven == set(gains_by_degree_of_freedom)


def test_the_arm_exerts_at_most_the_torque_of_robosuites_motors(panda_omron):
    world = panda_omron._world
    gains_by_degree_of_freedom = servo_gains_by_degree_of_freedom(world)
    model = create_robot(RobosuiteModelName.ROBOT, idn=0)

    for motor in model.actuator.iter("motor"):
        _, torque_limit = map(float, motor.get("ctrlrange").split())
        connection = world.get_connection_by_name(name=motor.get("joint"))
        assert (
            gains_by_degree_of_freedom[connection.raw_dof].torque_limit == torque_limit
        )


def test_the_fingers_grasp_with_the_franka_hands_force_and_speed(panda_omron):
    world = panda_omron._world
    gains_by_degree_of_freedom = servo_gains_by_degree_of_freedom(world)
    [gripper] = world.get_semantic_annotations_by_type(
        semantic_annotation_type=PandaOmronGripper
    )

    for joint_name in (PandaOmronJoint.LEFT_FINGER, PandaOmronJoint.RIGHT_FINGER):
        connection = world.get_connection_by_name(name=joint_name)
        assert gains_by_degree_of_freedom[connection.raw_dof] == ServoGains(
            stiffness=gripper.finger_stiffness,
            damping=0.0,
            torque_limit=gripper.grasping_force,
        )
        assert (
            connection.dynamics.damping == gripper.grasping_force / gripper.finger_speed
        )


def rolling_distance(
    mass: float, speed: float, damping: float, force_limit: float
) -> float:
    """
    :return: How far a body of ``mass`` rolls on from ``speed`` once a velocity servo
        with ``damping`` and ``force_limit`` is commanded to stand still, in metres:
        braking at the force limit while that is below the damping force, then decaying.
    """
    saturated_until = min(speed, force_limit / damping)
    braking_at_the_limit = (speed**2 - saturated_until**2) * mass / (2.0 * force_limit)
    return braking_at_the_limit + mass * saturated_until / damping


def test_the_base_stops_from_top_speed_within_a_stands_tolerance():
    world = World.create_with_root_body()
    robot = PandaOmronRobot().place_in(
        world, HomogeneousTransformationMatrix3Dimensional(reference_frame=world.root)
    )
    base = OmronMobileBase(idn=0)
    base_mass = mujoco.MjModel.from_xml_string(base.get_xml()).body_subtreemass[0]
    gains = robot.mobile_base.drive_servos.translation_gains
    drive = robot.drive
    top_speed = max(
        dof.limits.upper.velocity for dof in drive.active_dofs if dof != drive.yaw
    )

    distance = rolling_distance(
        base_mass + robot.mass, top_speed, gains.damping, gains.torque_limit
    )

    assert distance < StandAction.threshold


# %% placing the robots in a kitchen


def test_the_panda_omron_stands_on_a_drive_at_the_start_pose():
    world = World.create_with_root_body()
    start_pose = HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
        x=1.0, y=-0.5, z=0.0, yaw=0.3, reference_frame=world.root
    )

    robot = PandaOmronRobot().place_in(world, start_pose)

    assert isinstance(robot.root.parent_connection, OmniDrive)
    np.testing.assert_allclose(
        robot.root.global_pose.to_np(), start_pose.to_np(), atol=1e-9
    )


def test_the_panda_omron_acts_with_its_only_arm(panda_omron):
    [arm] = panda_omron.all_arms

    assert PandaOmronRobot().acting_arm(panda_omron) is arm


def test_the_panda_omron_wrist_belongs_to_its_acting_arm(panda_omron):
    task_robot = PandaOmronRobot()
    arm_bodies = task_robot.acting_arm(panda_omron).bodies

    assert all(body in arm_bodies for body in task_robot.wrist_bodies(panda_omron))


def test_the_pr2_wrist_belongs_to_its_acting_arm(pr2_world_copy):
    [pr2] = pr2_world_copy.get_semantic_annotations_by_type(
        semantic_annotation_type=PR2
    )
    task_robot = PR2Robot()
    arm_bodies = task_robot.acting_arm(pr2).bodies

    assert all(body in arm_bodies for body in task_robot.wrist_bodies(pr2))


def test_the_video_eye_is_hidden_from_the_panda_omron_video(panda_omron):
    task_robot = PandaOmronRobot()

    assert task_robot.video_eye(panda_omron) in task_robot.bodies_hidden_from_the_video(
        panda_omron
    )


# %% choosing a robot


@pytest.mark.parametrize(
    "model, task_robot_type",
    [(RobotModel.PR2, PR2Robot), (RobotModel.PANDA_OMRON, PandaOmronRobot)],
)
def test_a_robot_model_picks_its_robot(model, task_robot_type):
    assert isinstance(model.task_robot(), task_robot_type)


# %% keeping off itself


@pytest.fixture
def robosuite_panda_omron_with_base_motion(monkeypatch) -> mujoco.MjModel:
    """
    The PandaOmron as RoboCasa simulates it: its base still moves on joints of its own.
    """
    monkeypatch.setattr(
        PandaOmronDescription,
        "_remove_base_motion",
        staticmethod(lambda document: None),
    )
    return mujoco.MjModel.from_xml_string(PandaOmronDescription().document())


def test_it_keeps_off_itself_where_robocasa_simulates_contacts(
    panda_omron, robosuite_panda_omron_with_base_motion
):
    """
    With a margin wider than the robot, MuJoCo reports a contact for every pair of
    bodies it does not leave out, unless its midphase skips those far from each other.
    """
    model = robosuite_panda_omron_with_base_motion
    model.geom_margin[:] = 10
    model.opt.disableflags |= mujoco.mjtDisableBit.mjDSBL_MIDPHASE
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    simulated_pairs = {
        frozenset(model.body(model.geom_bodyid[geom]).name for geom in contact.geom)
        for contact in data.contact
    }
    fingers = AllowCollisionBetweenFingers(robot=panda_omron)
    fingers.update(world=panda_omron._world)
    pairs_of_fingers = {
        names_of_bodies(check) for check in fingers.allowed_collision_pairs
    }

    collision_manager = panda_omron._world.collision_manager
    collision_manager.update_collision_matrix()

    assert {
        names_of_bodies(check)
        for check in collision_manager.collision_matrix.collision_checks
    } == simulated_pairs - pairs_of_fingers - {
        frozenset({PandaOmronBody.FOREARM, PandaOmronBody.FLANGE})
    }


def test_it_keeps_clear_of_itself_with_its_arm_parked(panda_omron):
    """
    The robot can stand somewhere at all: with its arm parked, none of its own bodies is
    nearer to another than it has to keep.
    """
    world = panda_omron._world
    world.collision_manager.update_collision_matrix()
    for arm in panda_omron.all_arms:
        arm.get_joint_state_by_type(state_type=StaticJointState.PARK).apply_to(
            world=world
        )

    assert RobotClearance(world=world, robot=panda_omron).keeps_clear()


def names_of_bodies(check: CollisionCheck) -> frozenset[str]:
    """
    :param check: A pair of bodies.
    :return: Their names, in no order.
    """
    return frozenset({check.body_a.name.name, check.body_b.name.name})
