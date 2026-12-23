"""
Tests of what opening and closing :meth:`World.modify_world` blocks does to the world:

which degrees of freedom survive a nested block, what a block that modifies nothing
leaves behind, how the fields the model is built from are changed by record, and what
becomes of a state change another thread announces meanwhile.
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field

import numpy as np
import pytest

from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Vector3Dimensional,
)
from semantic_digital_twin.collision_checking.pybullet_collision_detector import (
    BulletCollisionDetector,
)
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from krrood_spatial_math.exceptions import ReferenceFrameMismatchError
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import (
    FixedConnection,
    ScrewAxisConnection,
)
from semantic_digital_twin.world_description.degree_of_freedom import DegreeOfFreedom
from semantic_digital_twin.world_description.geometry import Box, Scale
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body
from semantic_digital_twin.world_description.world_modification import (
    AttributeUpdateModification,
    SetDofHasHardwareInterface,
)

from .test_world import StateChangeRecordingCallback


# %% degrees of freedom across nested blocks


def test_nested_block_keeps_degree_of_freedom_of_outer_block(
    world_with_two_bodies: tuple[World, Body, Body],
):
    world, parent, child = world_with_two_bodies
    degree_of_freedom = DegreeOfFreedom(name=PrefixedName(name="hinge"))
    with world.modify_world():
        world.add_kinematic_structure_entity(kinematic_structure_entity=parent)
        world.add_degree_of_freedom(dof=degree_of_freedom)
        with world.modify_world():
            world.add_kinematic_structure_entity(kinematic_structure_entity=child)
        world.add_connection(
            connection=ScrewAxisConnection(
                screw_axis=ScrewAxisConnection.create_revolute_screw_axis(
                    axis=Vector3Dimensional.Z()
                ),
                parent=parent,
                child=child,
                raw_dof=degree_of_freedom,
            )
        )

    assert world.degrees_of_freedom == [degree_of_freedom]


# %% blocks that modify nothing


def test_empty_block_keeps_model_version(mini_world: World):
    version = mini_world.get_world_model_manager().version

    with mini_world.modify_world():
        pass

    assert mini_world.get_world_model_manager().version == version


def test_empty_block_is_not_recorded(mini_world: World):
    history = list(mini_world.get_world_model_manager().model_modification_blocks)

    with mini_world.modify_world():
        pass

    assert mini_world.get_world_model_manager().model_modification_blocks == history


def test_empty_block_announces_state_written_inside_it(mini_world: World):
    callback = StateChangeRecordingCallback(_world=mini_world)
    degree_of_freedom = mini_world.degrees_of_freedom[0]

    with mini_world.modify_world():
        mini_world.state[degree_of_freedom.id].position = 0.5

    assert callback.notifications == [True]


# %% moving the origin of a connection


def test_updating_connection_origin_is_recorded(mini_world: World):
    connection = mini_world.connections[0]

    with mini_world.modify_world():
        connection.update_parent_T_connection(
            parent_T_connection=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=1.0
            )
        )

    last_block = mini_world.get_world_model_manager().model_modification_blocks[-1]
    assert [type(modification) for modification in last_block] == [
        AttributeUpdateModification
    ]


def test_updating_connection_origin_moves_child(mini_world: World):
    connection = mini_world.connections[0]
    parent_T_connection = HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
        x=1.0
    )

    with mini_world.modify_world():
        connection.update_parent_T_connection(parent_T_connection=parent_T_connection)

    np.testing.assert_allclose(
        mini_world.compute_forward_kinematics_np(
            root=connection.parent, tip=connection.child
        ),
        parent_T_connection.to_np(),
    )


def test_rollback_of_connection_origin_update_restores_it(mini_world: World):
    connection = mini_world.connections[0]
    origin_before = connection.parent_T_connection_expression.to_np()
    version = mini_world.get_world_model_manager().version
    with mini_world.modify_world():
        connection.update_parent_T_connection(
            parent_T_connection=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                x=1.0
            )
        )

    mini_world.rollback_to_version(version=version)

    np.testing.assert_allclose(
        connection.parent_T_connection_expression.to_np(), origin_before
    )


# %% recorded changes of model fields


def test_updating_connection_origin_leaves_given_pose_unchanged(mini_world: World):
    connection = mini_world.connections[0]
    parent_T_connection = HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
        x=1.0
    )

    with mini_world.modify_world():
        connection.update_parent_T_connection(parent_T_connection=parent_T_connection)

    assert parent_T_connection.reference_frame is None


def test_updating_connection_origin_in_another_frame_raises(mini_world: World):
    connection = mini_world.connections[0]

    with pytest.raises(ReferenceFrameMismatchError):
        with mini_world.modify_world():
            connection.update_parent_T_connection(
                parent_T_connection=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=1.0, reference_frame=connection.child
                )
            )


def test_setting_hardware_interface_is_recorded(mini_world: World):
    with mini_world.modify_world():
        mini_world.set_dofs_has_hardware_interface(
            dofs=mini_world.degrees_of_freedom, value=True
        )

    last_block = mini_world.get_world_model_manager().model_modification_blocks[-1]
    assert [type(modification) for modification in last_block] == [
        SetDofHasHardwareInterface
    ]


# %% state changes another thread announces during a block


@dataclass(eq=False, kw_only=True)
class DetectorNotifiedDuringItsRebuild(BulletCollisionDetector):
    """
    A detector whose world another thread announces a state change of once the detector
    has rebuilt its objects, but not yet the kinematics that place them.
    """

    other_thread: ThreadPoolExecutor
    """
    Runs the announcement outside the thread that changes the world.
    """

    announcement: Future[None] | None = field(default=None, init=False)
    """
    The announcement the other thread was asked for during a block.
    """

    seconds_given_to_announcement: float = 0.2
    """
    How long the rebuild pauses for the announcement to finish or to start waiting.
    """

    def sync_world_model(self) -> None:
        """
        Overrides :meth:`BulletCollisionDetector.sync_world_model`: asks for the
        announcement afterwards, if a block is ending.
        """
        super().sync_world_model()
        if not self._world.world_is_being_modified:
            return
        self.announcement = self.other_thread.submit(self._world.notify_state_change)
        wait([self.announcement], timeout=self.seconds_given_to_announcement)


def add_box(*, world: World) -> None:
    """
    Fix a new body with a box as its collision shape to the root of ``world``.
    """
    box = Body(
        name=PrefixedName(name="added_box"),
        collision=ShapeCollection(shapes=[Box(scale=Scale(x=0.1, y=0.1, z=0.1))]),
    )
    world.add_connection(connection=FixedConnection(parent=world.root, child=box))


def test_state_change_of_another_thread_waits_until_the_model_is_rebuilt(
    mini_world: World,
):
    with ThreadPoolExecutor(max_workers=1) as other_thread:
        detector = DetectorNotifiedDuringItsRebuild(
            _world=mini_world, other_thread=other_thread
        )
        with mini_world.modify_world():
            add_box(world=mini_world)

    assert detector.announcement.exception() is None


def test_state_change_of_another_thread_is_announced_after_the_block(
    mini_world: World,
):
    callback = StateChangeRecordingCallback(_world=mini_world)
    with ThreadPoolExecutor(max_workers=1) as other_thread:
        with mini_world.modify_world(publish_changes=True):
            add_box(world=mini_world)
            announcement = other_thread.submit(
                mini_world.notify_state_change, publish_changes=False
            )
            wait([announcement], timeout=0.2)

    assert callback.notifications == [True, False]
