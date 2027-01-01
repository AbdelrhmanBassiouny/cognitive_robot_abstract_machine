import pytest

from semantic_digital_twin.datastructures.exceptions import (
    ConnectionNotInJointStateError,
)
from semantic_digital_twin.datastructures.joint_state import JointState
from semantic_digital_twin.robots.robot_parts import AbstractRobot
from semantic_digital_twin.testing import (
    StateChangeCounter,
    two_arm_robot_world,
    world_setup,
)

# %% applying a joint state to a world


def test_applying_a_joint_state_announces_one_state_change(two_arm_robot_world):
    world = two_arm_robot_world
    right_joint = world.get_connection_by_name(name="r_joint_1")
    left_joint = world.get_connection_by_name(name="l_joint_1")
    joint_state = JointState.from_mapping(mapping={right_joint: 0.5, left_joint: -0.25})
    counter = StateChangeCounter(_world=world)

    joint_state.apply_to(world=world)

    assert counter.count == 1
    assert right_joint.position == 0.5
    assert left_joint.position == -0.25


def test_applying_a_joint_state_respects_multiplier_and_offset(world_setup):
    world, l1, l2, _, _, _ = world_setup
    prismatic_connection = world.get_connection(parent=l1, child=l2)
    prismatic_connection.multiplier = 2.0
    prismatic_connection.offset = 0.5

    JointState.from_mapping(mapping={prismatic_connection: 1.5}).apply_to(world=world)

    assert prismatic_connection.position == 1.5
    assert world.state[prismatic_connection.raw_dof.id].position == 0.5


# %% reading the target value of one connection


def test_a_joint_state_gives_the_target_value_of_each_of_its_connections(
    two_arm_robot_world,
):
    right_joint = two_arm_robot_world.get_connection_by_name(name="r_joint_1")
    left_joint = two_arm_robot_world.get_connection_by_name(name="l_joint_1")
    joint_state = JointState.from_mapping(mapping={right_joint: 0.5, left_joint: -0.25})

    assert [
        joint_state.target_value(connection=right_joint),
        joint_state.target_value(connection=left_joint),
    ] == [0.5, -0.25]


def test_a_joint_state_has_no_target_value_for_a_connection_it_leaves_out(
    two_arm_robot_world,
):
    right_joint = two_arm_robot_world.get_connection_by_name(name="r_joint_1")
    left_joint = two_arm_robot_world.get_connection_by_name(name="l_joint_1")
    joint_state = JointState.from_mapping(mapping={right_joint: 0.5})

    with pytest.raises(ConnectionNotInJointStateError):
        joint_state.target_value(connection=left_joint)


# %% joint states in sets and as keys


def test_equal_joint_states_have_equal_hashes(world_setup):
    world, l1, l2, _, r1, r2 = world_setup
    mapping = {
        world.get_connection(parent=l1, child=l2): 0.5,
        world.get_connection(parent=r1, child=r2): -0.25,
    }
    joint_state = JointState.from_mapping(mapping=mapping)
    equal_joint_state = JointState.from_mapping(mapping=mapping)

    assert joint_state == equal_joint_state
    assert hash(joint_state) == hash(equal_joint_state)


def test_a_set_tells_joint_states_with_different_target_values_apart(world_setup):
    world, l1, l2, _, _, _ = world_setup
    connection = world.get_connection(parent=l1, child=l2)
    opened = JointState.from_mapping(mapping={connection: 0.5})
    closed = JointState.from_mapping(mapping={connection: 0.0})
    opened_again = JointState.from_mapping(mapping={connection: 0.5})

    assert {opened, closed, opened_again} == {opened, closed}
    assert closed not in {opened}


def test_a_joint_state_is_found_in_a_set_after_it_is_assigned_to_a_robot(
    cylinder_bot_world,
):
    [robot] = cylinder_bot_world.get_semantic_annotations_by_type(
        semantic_annotation_type=AbstractRobot
    )
    joint_state = JointState()
    joint_states = {joint_state}

    joint_state.assign_to_robot(robot=robot)

    assert joint_state in joint_states
