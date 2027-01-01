"""
Tests of simulating joints whose position is a scaled and shifted copy of the position
of a degree of freedom, such as joints that follow another one.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import timedelta

import mujoco
import pytest

from krrood_spatial_math.spatial_types import Vector3Dimensional
from semantic_digital_twin.adapters.multi_sim import (
    MujocoActuator,
    MujocoBuilder,
    MujocoSim,
)
from semantic_digital_twin.adapters.urdf import URDFParser
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.robots.minimal_robot import MinimalRobot
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connection_properties import (
    ServoGains,
    VelocityServoGains,
)
from semantic_digital_twin.world_description.connections import ScrewAxisConnection
from semantic_digital_twin.world_description.degree_of_freedom import (
    DegreeOfFreedom,
    DegreeOfFreedomLimits,
)
from semantic_digital_twin.world_description.inertial_properties import Inertial
from semantic_digital_twin.world_description.world_entity import (
    Actuator,
    Body,
    PositionServo,
    VelocityServo,
)

# %% worlds


@pytest.fixture
def mimicking_slides_world() -> World:
    """
    :return: Two slides, of which ``follower_joint`` mimics ``leader_joint`` with a
        ratio and an offset.
    """
    return URDFParser.from_file(
        file_path=os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "dataset",
            "mimicking_slides.urdf",
        )
    ).create_world()


def _add_slide(
    *,
    world: World,
    name: str,
    degree_of_freedom: DegreeOfFreedom,
    multiplier: float = 1.0,
    offset: float = 0.0,
) -> None:
    """
    Add a body of one kilogram that slides along the x axis of the root.

    :param world: The world to add it to, in an open modification block.
    :param name: The name of the joint.
    :param degree_of_freedom: The degree of freedom the joint moves with.
    :param multiplier: How far the joint moves per meter of the degree of freedom.
    :param offset: The position of the joint while the degree of freedom is at zero.
    """
    body = Body(name=PrefixedName(name=f"{name}_body"), inertial=Inertial(mass=1.0))
    world.add_connection(
        connection=ScrewAxisConnection(
            name=PrefixedName(name=name),
            parent=world.root,
            child=body,
            raw_dof=degree_of_freedom,
            multiplier=multiplier,
            offset=offset,
            screw_axis=ScrewAxisConnection.create_prismatic_screw_axis(
                axis=Vector3Dimensional.X(reference_frame=body)
            ),
        )
    )


@pytest.fixture
def leader() -> DegreeOfFreedom:
    """
    :return: The degree of freedom both slides of :func:`follower_first_world` move
        with.
    """
    return DegreeOfFreedom(name=PrefixedName(name="leader"))


@pytest.fixture
def follower_first_world(leader) -> World:
    """
    :return: Two slides, of which ``follower``, added first, follows ``leader``.
    """
    world = World()
    with world.modify_world():
        world.add_body(body=Body(name=PrefixedName(name="root")))
        world.add_degree_of_freedom(dof=leader)
        _add_slide(
            world=world,
            name="follower",
            degree_of_freedom=leader,
            multiplier=-2.0,
            offset=0.1,
        )
        _add_slide(world=world, name="leader", degree_of_freedom=leader)
    return world


@pytest.fixture
def leader_servo(leader) -> PositionServo:
    """
    :return: A servo on :func:`leader`, not added to a world yet.
    """
    servo = PositionServo(
        name=PrefixedName(name="leader_servo"),
        gains=ServoGains(stiffness=100.0, damping=20.0, torque_limit=50.0),
    )
    servo.add_dof(dof=leader)
    return servo


# %% simulations


@pytest.fixture
def simulated_worlds() -> Iterator[list[MujocoSim]]:
    """
    :return: A list whose simulations are stopped after the test.
    """
    simulations = []
    yield simulations
    for simulation in simulations:
        simulation.stop_simulation()


def _start_simulation(*, world: World, simulated_worlds: list[MujocoSim]) -> MujocoSim:
    """
    :param world: The world to simulate.
    :param simulated_worlds: Where to add the simulation, so that it is stopped.
    :return: The simulation, started without a physics thread.
    """
    simulation = MujocoSim(world=world, headless=True)
    simulation.start_stepped_simulation()
    simulated_worlds.append(simulation)
    return simulation


def _joint_positions(*, simulation: MujocoSim, joint_names: list[str]) -> list[float]:
    """
    :param simulation: The simulation to read.
    :param joint_names: The names of joints of one degree of freedom.
    :return: The position MuJoCo holds for each of them.
    """
    return [
        float(simulation.simulator._mj_data.joint(joint_name).qpos[0])
        for joint_name in joint_names
    ]


# %% tests


def test_joints_start_where_the_world_has_them(
    mimicking_slides_world, simulated_worlds
):
    mimicking_slides_world.get_connection_by_name(name="leader_joint").position = 0.3
    simulation = _start_simulation(
        world=mimicking_slides_world, simulated_worlds=simulated_worlds
    )

    simulation.step_simulation(duration=timedelta(seconds=1))

    assert _joint_positions(
        simulation=simulation, joint_names=["leader_joint", "follower_joint"]
    ) == pytest.approx([0.3, 0.1 - 2 * 0.3], abs=1e-3)


def test_a_robots_following_joint_is_moved_to_its_own_position(
    mimicking_slides_world, simulated_worlds
):
    with mimicking_slides_world.modify_world():
        MinimalRobot.from_world(world=mimicking_slides_world)
    simulation = _start_simulation(
        world=mimicking_slides_world, simulated_worlds=simulated_worlds
    )

    mimicking_slides_world.get_connection_by_name(name="leader_joint").position = 0.3

    assert _joint_positions(
        simulation=simulation, joint_names=["leader_joint", "follower_joint"]
    ) == pytest.approx([0.3, 0.1 - 2 * 0.3])


def test_a_scaled_joint_no_other_joint_leads_keeps_its_position(simulated_worlds):
    world = World()
    slide = DegreeOfFreedom(name=PrefixedName(name="slide"))
    with world.modify_world():
        world.add_body(body=Body(name=PrefixedName(name="root")))
        world.add_degree_of_freedom(dof=slide)
        _add_slide(
            world=world,
            name="slide",
            degree_of_freedom=slide,
            multiplier=-2.0,
            offset=0.1,
        )
    connection = world.get_connection_by_name(name="slide")
    connection.position = 0.7
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    simulation.step_simulation(duration=timedelta(seconds=0.1))

    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([0.7])
    assert connection.position == pytest.approx(0.7)


def test_an_actuator_is_built_on_the_joint_its_degree_of_freedom_is_named_after(
    follower_first_world, leader_servo, tmp_path
):
    with follower_first_world.modify_world():
        follower_first_world.add_actuator(actuator=leader_servo)
    builder = MujocoBuilder()

    builder.build_world(
        world=follower_first_world, file_path=str(tmp_path / "scene.xml")
    )

    [actuator] = builder.spec.actuators
    assert actuator.target == "leader"


def test_an_actuator_added_to_a_running_simulation_drives_the_same_joint(
    follower_first_world, leader, simulated_worlds
):
    simulation = _start_simulation(
        world=follower_first_world, simulated_worlds=simulated_worlds
    )
    actuator = Actuator(name=PrefixedName(name="motor"))
    actuator.add_dof(dof=leader)

    with follower_first_world.modify_world():
        follower_first_world.add_actuator(actuator=actuator)

    model = simulation.simulator._mj_model
    [joint_index] = model.actuator("motor").trnid[:1]
    assert mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_JOINT, joint_index) == "leader"


def test_a_servo_moves_the_joint_and_its_follower_to_their_positions(
    follower_first_world, leader_servo, simulated_worlds
):
    with follower_first_world.modify_world():
        follower_first_world.add_actuator(actuator=leader_servo)
    simulation = _start_simulation(
        world=follower_first_world, simulated_worlds=simulated_worlds
    )

    follower_first_world.get_connection_by_name(name="leader").position = 0.3
    simulation.step_simulation(duration=timedelta(seconds=5))

    assert _joint_positions(
        simulation=simulation, joint_names=["leader", "follower"]
    ) == pytest.approx([0.3, 0.1 - 2 * 0.3], abs=1e-2)


# %% servos on scaled joints


@dataclass(kw_only=True)
class JointScaling:
    """
    How a joint moves with its degree of freedom.
    """

    multiplier: float
    """
    How far the joint moves per meter of the degree of freedom.
    """

    offset: float = 0.0
    """
    The position of the joint while the degree of freedom is at zero.
    """


@pytest.fixture(
    params=[
        JointScaling(multiplier=-1.0),
        JointScaling(multiplier=2.0),
        JointScaling(multiplier=2.0, offset=0.1),
    ],
    ids=["mirrored", "doubled", "doubled and shifted"],
)
def scaling(request) -> JointScaling:
    """
    :return: A way a joint moves otherwise than its degree of freedom.
    """
    return request.param


def _servoed_slide(
    *, scaling: JointScaling, limits: DegreeOfFreedomLimits | None = None
) -> World:
    """
    :param scaling: How the slide moves with its degree of freedom.
    :param limits: The limits of the degree of freedom.
    :return: A world with one servoed slide named ``slide``.
    """
    world = World()
    slide = DegreeOfFreedom(name=PrefixedName(name="slide"), limits=limits)
    servo = PositionServo(
        name=PrefixedName(name="slide_servo"),
        gains=ServoGains(stiffness=100.0, damping=20.0, torque_limit=50.0),
    )
    servo.add_dof(dof=slide)
    with world.modify_world():
        world.add_body(body=Body(name=PrefixedName(name="root")))
        world.add_degree_of_freedom(dof=slide)
        _add_slide(
            world=world,
            name="slide",
            degree_of_freedom=slide,
            multiplier=scaling.multiplier,
            offset=scaling.offset,
        )
        world.add_actuator(actuator=servo)
    return world


def test_a_servo_moves_a_scaled_joint_to_its_commanded_position(
    scaling, simulated_worlds
):
    """
    Commanding the same position again keeps the joint there.
    """
    world = _servoed_slide(scaling=scaling)
    connection = world.get_connection_by_name(name="slide")
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    for _ in range(3):
        connection.position = 0.3
        simulation.step_simulation(duration=timedelta(seconds=2))

    assert connection.position == pytest.approx(0.3, abs=1e-2)
    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([0.3], abs=1e-2)


def test_a_servo_is_controlled_within_the_limits_of_its_scaled_joint(scaling, tmp_path):
    world = _servoed_slide(
        scaling=scaling,
        limits=DegreeOfFreedomLimits.from_position_range_and_speed(
            lower_position=-0.2, upper_position=0.5
        ),
    )
    builder = MujocoBuilder()

    builder.build_world(world=world, file_path=str(tmp_path / "scene.xml"))

    [actuator] = builder.spec.actuators
    [joint] = builder.spec.joints
    assert list(actuator.ctrlrange) == pytest.approx(list(joint.range))
    limits = world.get_connection_by_name(name="slide").dof.limits
    assert list(actuator.ctrlrange) == pytest.approx(
        [limits.lower.position, limits.upper.position]
    )


def test_a_velocity_servo_moves_a_scaled_joint_at_its_commanded_velocity(
    scaling, simulated_worlds
):
    world = _servoed_slide(scaling=scaling)
    [position_servo] = world.actuators
    [slide] = position_servo.dofs
    servo = VelocityServo(
        name=PrefixedName(name="slide_velocity_servo"),
        gains=VelocityServoGains(damping=100.0, torque_limit=50.0),
    )
    servo.add_dof(dof=slide)
    with world.modify_world():
        world.remove_actuator(actuator=position_servo)
        world.add_actuator(actuator=servo)
    connection = world.get_connection_by_name(name="slide")
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    connection.velocity = 0.2
    simulation.step_simulation(duration=timedelta(seconds=1))

    assert simulation.simulator._mj_data.joint("slide").qvel[0] == pytest.approx(
        0.2, abs=1e-3
    )


# %% followers of scaled joints


def _scaled_leader_world(*, scaling: JointScaling) -> World:
    """
    :param scaling: How ``leader`` moves with its degree of freedom.
    :return: Two slides, of which ``follower`` follows the scaled ``leader``.
    """
    world = World()
    leader = DegreeOfFreedom(name=PrefixedName(name="leader"))
    with world.modify_world():
        world.add_body(body=Body(name=PrefixedName(name="root")))
        world.add_degree_of_freedom(dof=leader)
        _add_slide(
            world=world,
            name="leader",
            degree_of_freedom=leader,
            multiplier=scaling.multiplier,
            offset=scaling.offset,
        )
        _add_slide(
            world=world,
            name="follower",
            degree_of_freedom=leader,
            multiplier=-1.0,
            offset=0.2,
        )
    return world


@pytest.mark.parametrize("has_servo", [False, True], ids=["idle", "servoed"])
def test_a_joint_follows_a_scaled_joint(scaling, has_servo, simulated_worlds):
    world = _scaled_leader_world(scaling=scaling)
    connections = [
        world.get_connection_by_name(name=name) for name in ("leader", "follower")
    ]
    if has_servo:
        servo = PositionServo(
            name=PrefixedName(name="leader_servo"),
            gains=ServoGains(stiffness=100.0, damping=20.0, torque_limit=50.0),
        )
        servo.add_dof(dof=connections[0].raw_dof)
        with world.modify_world():
            world.add_actuator(actuator=servo)
    else:
        connections[0].position = 0.4
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    connections[0].position = 0.4
    expected = [connection.position for connection in connections]
    simulation.step_simulation(duration=timedelta(seconds=5))

    assert _joint_positions(
        simulation=simulation, joint_names=["leader", "follower"]
    ) == pytest.approx(expected, abs=1e-2)


# %% actuators MuJoCo describes


@pytest.fixture
def position_actuator() -> MujocoActuator:
    """
    :return: What MuJoCo knows about an actuator that holds the position it is
        controlled to.
    """
    return MujocoActuator(
        gain_parameters=[100.0] + [0.0] * 9,
        bias_type=mujoco.mjtBias.mjBIAS_AFFINE,
        bias_parameters=[0.0, -100.0, -20.0] + [0.0] * 7,
    )


def _slide_with_actuator(*, scaling: JointScaling, actuator: MujocoActuator) -> World:
    """
    :param scaling: How the slide moves with its degree of freedom.
    :param actuator: What MuJoCo knows about the actuator of the slide.
    :return: A world with one slide named ``slide``.
    """
    world = _servoed_slide(scaling=scaling)
    [servo] = world.actuators
    described_actuator = Actuator(name=PrefixedName(name="slide_actuator"))
    described_actuator.add_dof(dof=servo.dofs[0])
    described_actuator.add_simulator_property(simulator_property=actuator)
    with world.modify_world():
        world.remove_actuator(actuator=servo)
        world.add_actuator(actuator=described_actuator)
    return world


def test_a_motor_that_is_not_commanded_leaves_a_shifted_joint_at_rest(
    simulated_worlds,
):
    world = _slide_with_actuator(
        scaling=JointScaling(multiplier=1.0, offset=0.1),
        actuator=MujocoActuator(gain_parameters=[10.0] + [0.0] * 9),
    )
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    simulation.step_simulation(duration=timedelta(seconds=1))

    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([0.1])


def test_an_actuator_that_integrates_a_velocity_is_not_commanded_to_a_position(
    simulated_worlds,
):
    world = _slide_with_actuator(
        scaling=JointScaling(multiplier=1.0, offset=0.1),
        actuator=MujocoActuator(
            dynamics_type=mujoco.mjtDyn.mjDYN_INTEGRATOR,
            gain_parameters=[100.0] + [0.0] * 9,
            bias_type=mujoco.mjtBias.mjBIAS_AFFINE,
            bias_parameters=[0.0, -100.0, -20.0] + [0.0] * 7,
        ),
    )
    [actuator] = world.actuators
    commanded = actuator.set_point
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    simulation.step_simulation(duration=timedelta(seconds=1))

    assert simulation.simulator._mj_data.ctrl.tolist() == [commanded]


def test_a_position_actuator_moves_a_scaled_joint_to_its_commanded_position(
    scaling, position_actuator, simulated_worlds
):
    world = _slide_with_actuator(
        scaling=scaling,
        actuator=position_actuator,
    )
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    world.get_connection_by_name(name="slide").position = 0.3
    simulation.step_simulation(duration=timedelta(seconds=5))

    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([0.3], abs=1e-2)


# %% joints added while the simulation runs


def test_a_joint_added_to_a_running_simulation_starts_at_its_position(
    scaling, simulated_worlds
):
    world = World()
    slide = DegreeOfFreedom(name=PrefixedName(name="slide"))
    with world.modify_world():
        world.add_body(body=Body(name=PrefixedName(name="root")))
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    with world.modify_world():
        world.add_degree_of_freedom(dof=slide)
        _add_slide(
            world=world,
            name="slide",
            degree_of_freedom=slide,
            multiplier=scaling.multiplier,
            offset=scaling.offset,
        )
    simulation.step_simulation(duration=timedelta(seconds=0.1))

    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([scaling.offset])
    assert world.get_connection_by_name(name="slide").position == pytest.approx(
        scaling.offset
    )


def test_a_joint_added_with_its_position_actuator_stays_at_its_position(
    position_actuator, simulated_worlds
):
    world = World()
    slide = DegreeOfFreedom(name=PrefixedName(name="slide"))
    actuator = Actuator(name=PrefixedName(name="slide_actuator"))
    actuator.add_dof(dof=slide)
    actuator.add_simulator_property(simulator_property=position_actuator)
    with world.modify_world():
        world.add_body(body=Body(name=PrefixedName(name="root")))
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)

    with world.modify_world():
        world.add_degree_of_freedom(dof=slide)
        _add_slide(world=world, name="slide", degree_of_freedom=slide, offset=0.1)
        world.add_actuator(actuator=actuator)
        world.state[slide.id].position = 0.5
    simulation.step_simulation(duration=timedelta(seconds=1))

    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([0.6], abs=1e-2)


def test_an_actuator_keeps_its_command_while_another_joint_is_added(
    position_actuator, simulated_worlds
):
    world = _slide_with_actuator(
        scaling=JointScaling(multiplier=1.0, offset=0.0), actuator=position_actuator
    )
    other_slide = DegreeOfFreedom(name=PrefixedName(name="other_slide"))
    simulation = _start_simulation(world=world, simulated_worlds=simulated_worlds)
    world.get_connection_by_name(name="slide").position = 0.5
    simulation.step_simulation(duration=timedelta(seconds=0.1))

    with world.modify_world():
        world.add_degree_of_freedom(dof=other_slide)
        _add_slide(world=world, name="other_slide", degree_of_freedom=other_slide)
    simulation.step_simulation(duration=timedelta(seconds=5))

    assert _joint_positions(
        simulation=simulation, joint_names=["slide"]
    ) == pytest.approx([0.5], abs=1e-2)
