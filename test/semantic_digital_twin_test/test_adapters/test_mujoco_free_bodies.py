"""
Tests of how a body that moves freely is exchanged between the world and MuJoCo.
"""

from __future__ import annotations

import pytest
from scipy.spatial.transform import Rotation

from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Point3Dimensional,
    RotationMatrix,
)
from semantic_digital_twin.adapters.multi_sim import MujocoSim
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import Connection6DoF
from semantic_digital_twin.world_description.geometry import Box, Scale
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body


# %% a body placed away from the frame its connection moves


@pytest.fixture
def shifted_connection() -> Connection6DoF:
    """
    :return: The connection of a free box, whose own frame is shifted and turned against
        the frame the connection moves.
    """
    world = World.create_with_root_body()
    box = Body(
        name=PrefixedName(name="box"),
        collision=ShapeCollection(shapes=[Box(scale=Scale(x=0.2, y=0.2, z=0.2))]),
    )
    with world.modify_world():
        connection = Connection6DoF.create_with_dofs(
            world=world,
            parent=world.root,
            child=box,
            parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                z=1.0, roll=0.3
            ),
            connection_T_child_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=0.5, y=0.1, yaw=0.7
            ),
        )
        world.add_connection(connection=connection)
    return connection


def test_a_pose_written_to_a_free_body_reaches_the_simulation_and_comes_back(
    shifted_connection,
):
    world = shifted_connection.child._world
    simulation = MujocoSim(world=world, headless=True)
    expected = HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
        x=0.4, y=-0.3, z=1.25, roll=0.2, yaw=1.1, reference_frame=world.root
    )
    try:
        shifted_connection.origin = expected
        x, y, z, *orientation = simulation.simulator._mj_data.joint(0).qpos.copy()
        simulation.synchronizer.copy_simulation_state_to_world()
    finally:
        simulation.synchronizer.stop()

    simulated = HomogeneousTransformationMatrix3Dimensional.from_point_rotation_matrix(
        point=Point3Dimensional(x, y, z),
        rotation_matrix=RotationMatrix(
            data=Rotation.from_quat(orientation, scalar_first=True).as_matrix()
        ),
    )
    assert simulated.to_np() == pytest.approx(expected.to_np(), abs=1e-6)
    assert shifted_connection.origin.to_np() == pytest.approx(
        expected.to_np(), abs=1e-6
    )
