"""
Tests of watching what loose things go through: blocks that lie, fall and press on one
another in a physical simulation.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from experiments.robocasa_atomic_tasks.body_loads import BodyLoad, BodyLoadWatch
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.adapters.multi_sim import MujocoSim
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import Connection6DoF
from semantic_digital_twin.world_description.geometry import Box, Scale
from semantic_digital_twin.world_description.inertial_properties import Inertial
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body

from ...pytest_environment import runs_in_continuous_integration
from .conftest import box_body

pytestmark = pytest.mark.skipif(
    not runs_in_continuous_integration(), reason="MuJoCo tests only run in CI"
)

EDGE_LENGTH = 0.1
"""
How long the edges of a block are, in metres.
"""

# %% blocks above a floor


def blocks_above_the_floor(*undersides: float) -> list[Body]:
    """
    :param undersides: How high the underside of each block is above the floor, in
        metres.
    :return: The blocks, free to move, one above the other, in a world with a floor.
    """
    world = World()
    blocks = []
    for index in range(len(undersides)):
        shapes = ShapeCollection(
            shapes=[Box(scale=Scale(x=EDGE_LENGTH, y=EDGE_LENGTH, z=EDGE_LENGTH))]
        )
        blocks.append(
            Body(
                name=PrefixedName(name=f"block_{index}"),
                collision=shapes,
                inertial=Inertial.from_uniform_density(density=1000.0, shapes=shapes),
            )
        )
    with world.modify_world():
        root = Body(name=PrefixedName(name="root"))
        world.add_kinematic_structure_entity(kinematic_structure_entity=root)
        box_body(world, root, "floor", Scale(x=2, y=2, z=0.1), [0.0, 0.0, -0.05])
        for block in blocks:
            world.add_connection(
                connection=Connection6DoF.create_with_dofs(
                    world=world, parent=root, child=block
                )
            )
    for block, underside in zip(blocks, undersides):
        stand_block_at(block=block, underside=underside)
    return blocks


def stand_block_at(*, block: Body, underside: float, roll: float = 0.0) -> None:
    """
    Put a block somewhere above the middle of the floor.

    :param block: The block.
    :param underside: How high its underside is when it does not lean, in metres.
    :param roll: How far it leans, in radians.
    """
    block.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            z=underside + EDGE_LENGTH / 2,
            roll=roll,
            reference_frame=block._world.root,
        )
    )


def loads_in_the_physics(
    *, blocks: list[Body], settling_time: float = 0.0, duration: float = 1.0
) -> dict[str, BodyLoad]:
    """
    :param blocks: The blocks watched.
    :param settling_time: How long the physics runs before they are watched, in seconds.
    :param duration: How long they are watched, in seconds.
    :return: What each block went through, by its name.
    """
    simulation = MujocoSim(world=blocks[0]._world, headless=True)
    simulation.start_stepped_simulation()
    watch = BodyLoadWatch(simulation=simulation, bodies=blocks)
    try:
        simulation.step_simulation(duration=timedelta(seconds=settling_time))
        with watch.watching():
            simulation.step_simulation(duration=timedelta(seconds=duration))
        simulation.step_simulation(duration=timedelta(seconds=settling_time))
    finally:
        simulation.stop_simulation()
    return watch.loads


# %% falling


def test_a_block_at_rest_does_not_fall():
    [block] = blocks_above_the_floor(0.0)

    loads = loads_in_the_physics(blocks=[block])

    assert loads[block.name.name].deepest_fall == pytest.approx(0.0, abs=0.001)


def test_a_block_that_drops_onto_the_floor_falls_as_deep_as_it_hung_above_it():
    [block] = blocks_above_the_floor(0.5)

    loads = loads_in_the_physics(blocks=[block])

    assert loads[block.name.name].deepest_fall == pytest.approx(0.5, abs=0.02)


def test_blocks_that_drop_while_they_touch_each_other_fall():
    blocks = blocks_above_the_floor(0.5, 0.5 + EDGE_LENGTH)

    loads = loads_in_the_physics(blocks=blocks)

    assert [loads[block.name.name].deepest_fall for block in blocks] == pytest.approx(
        [0.5, 0.5], abs=0.03
    )


# %% pressing


def test_a_block_is_pressed_by_the_one_that_carries_it_with_its_weight():
    lower, upper = blocks_above_the_floor(0.0, EDGE_LENGTH)

    load = loads_in_the_physics(blocks=[lower, upper], settling_time=1.0)[
        upper.name.name
    ]

    assert load.pressed_by == lower.name.name
    assert load.strongest_press == pytest.approx(upper.inertial.mass * 9.81, rel=0.05)
