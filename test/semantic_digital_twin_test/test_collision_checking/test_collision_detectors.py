import itertools
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field

import pytest

from semantic_digital_twin.collision_checking.collision_detector import (
    CollisionCheckingResult,
)
from semantic_digital_twin.collision_checking.collision_matrix import (
    CollisionCheck,
    CollisionMatrix,
)
from semantic_digital_twin.collision_checking.pybullet_collision_detector import (
    BulletCollisionDetector,
)
from semantic_digital_twin.collision_checking.trimesh_collision_detector import (
    FCLCollisionDetector,
)
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.testing import world_setup_simple
from semantic_digital_twin.world_description.connections import FixedConnection
from semantic_digital_twin.world_description.world_entity import Body
import numpy as np

collision_detectors = [BulletCollisionDetector, FCLCollisionDetector]


@pytest.mark.parametrize("collision_detector", collision_detectors)
def test_simple_collision(world_setup_simple, collision_detector):
    world, body1, body2, body3, body4, body5 = world_setup_simple
    tcd = collision_detector(_world=world)
    collision = tcd.check_collision_between_bodies(body_a=body1, body_b=body2)
    assert collision
    assert {collision.body_a, collision.body_b} == {body1, body2}


@pytest.mark.parametrize("collision_detector", collision_detectors)
def test_contact_distance(world_setup_simple, collision_detector):
    world, box, cylinder, sphere, mesh, compound = world_setup_simple
    cylinder.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=1, y=0, z=0, reference_frame=cylinder.parent_connection.parent
        )
    )
    tcd = collision_detector(_world=world)
    collision = tcd.check_collision_between_bodies(
        body_a=cylinder, body_b=sphere, distance=10
    )
    assert collision

    if collision.body_a == cylinder:
        map_P_cylinder = collision.root_P_point_on_body_a
        map_P_sphere = collision.root_P_point_on_body_b
        map_V_contact_normal = -collision.root_V_contact_normal_from_b_to_a
        assert collision.body_b == sphere
    else:
        map_P_sphere = collision.root_P_point_on_body_a
        map_P_cylinder = collision.root_P_point_on_body_b
        map_V_contact_normal = collision.root_V_contact_normal_from_b_to_a
        assert collision.body_b == cylinder
        assert collision.body_a == sphere

    assert np.allclose(map_P_cylinder, [0.75, 0, 0, 1], atol=1e-5)
    assert np.allclose(map_P_sphere, [0.1, 0, 0, 1], atol=1e-5)
    assert np.allclose(map_V_contact_normal, [-1, 0, 0, 0], atol=1e-5)
    assert np.isclose(collision.distance, 0.65)


@pytest.mark.parametrize("collision_detector", collision_detectors)
@pytest.mark.parametrize("directions", [[1, 0, 0], [0, 1, 0]])
def test_contact_distance_compound_front(
    world_setup_simple, collision_detector, directions
):
    world, box, cylinder, sphere, mesh, compound = world_setup_simple
    sphere.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=directions[0],
            y=directions[1],
            z=directions[2],
            reference_frame=sphere.parent_connection.parent,
        )
    )
    tcd = collision_detector(_world=world)
    collision_compound = tcd.check_collision_between_bodies(
        body_a=sphere, body_b=compound, distance=10
    )
    collision_box = tcd.check_collision_between_bodies(
        body_a=sphere, body_b=box, distance=10
    )

    if collision_box.body_a == sphere:
        map_P_sphere1 = collision_box.root_P_point_on_body_a
        map_P_box = collision_box.root_P_point_on_body_b
    else:
        map_P_box = collision_box.root_P_point_on_body_a
        map_P_sphere1 = collision_box.root_P_point_on_body_b

    if collision_compound.body_a == sphere:
        map_P_sphere2 = collision_compound.root_P_point_on_body_a
        map_P_compound = collision_compound.root_P_point_on_body_b
    else:
        map_P_compound = collision_compound.root_P_point_on_body_a
        map_P_sphere2 = collision_compound.root_P_point_on_body_b

    assert np.allclose(map_P_sphere1, map_P_sphere2, atol=1e-3)
    assert np.allclose(map_P_compound, map_P_box, atol=1e-3)

    assert np.isclose(collision_compound.distance, collision_box.distance)


@pytest.mark.parametrize("collision_detector", collision_detectors)
def test_no_collision(world_setup_simple, collision_detector):
    world, body1, body2, body3, body4, body5 = world_setup_simple
    body1.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=1, y=1, z=1, reference_frame=body1.parent_connection.parent
        )
    )
    tcd = collision_detector(_world=world)
    collision = tcd.check_collision_between_bodies(body_a=body1, body_b=body2)
    assert not collision


@pytest.mark.parametrize("collision_detector", collision_detectors)
def test_all_collisions(world_setup_simple, collision_detector):
    world, body1, body2, body3, body4, body5 = world_setup_simple
    tcd = collision_detector(_world=world)
    body3.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=-10, y=-10, z=10, reference_frame=body3.parent_connection.parent
        )
    )
    body4.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=10, y=10, z=10, reference_frame=body4.parent_connection.parent
        )
    )
    body5.parent_connection.origin = (
        HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=-10, y=-10, z=-10, reference_frame=body5.parent_connection.parent
        )
    )

    collisions = tcd.check_collisions(
        collision_matrix=CollisionMatrix.create_all_checks(distance=0.0001, world=world)
    ).contacts
    assert len(collisions) == 1
    assert {collisions[0].body_a, collisions[0].body_b} == {body1, body2}


# %% a check while another thread changes the world's model


@dataclass(eq=False, kw_only=True)
class DetectorCheckedDuringItsRebuild(BulletCollisionDetector):
    """
    A detector that another thread asks for a check while it rebuilds its objects.
    """

    other_thread: ThreadPoolExecutor
    """
    Runs the check outside the thread that changes the world.
    """

    collision_matrix: CollisionMatrix | None = None
    """
    What the other thread checks during the next rebuild, or ``None`` for no check.
    """

    check: Future[CollisionCheckingResult] | None = field(default=None, init=False)
    """
    The check the other thread was asked for.
    """

    seconds_given_to_check: float = 0.2
    """
    How long the rebuild pauses for the check to finish or to start waiting.
    """

    def add_body(self, *, body: Body) -> None:
        """
        Overrides :meth:`BulletCollisionDetector.add_body`: asks for the check before
        the first body is added.
        """
        if self.collision_matrix is not None and self.check is None:
            self.check = self.other_thread.submit(
                self.check_collisions, collision_matrix=self.collision_matrix
            )
            wait([self.check], timeout=self.seconds_given_to_check)
        super().add_body(body=body)


def test_a_check_waits_for_the_model_change_of_another_thread(cylinder_bot_world):
    world = cylinder_bot_world
    body1, body2, *_ = world.bodies_with_collision
    with ThreadPoolExecutor(max_workers=1) as other_thread:
        detector = DetectorCheckedDuringItsRebuild(
            _world=world, other_thread=other_thread
        )
        detector.collision_matrix = CollisionMatrix(
            collision_checks={
                CollisionCheck.create_and_validate(
                    body_a=body1, body_b=body2, distance=10.0
                )
            }
        )
        expected = detector.check_collisions(collision_matrix=detector.collision_matrix)
        with world.modify_world():
            new_body = Body(name=PrefixedName(name="added", prefix="test"))
            world.add_connection(
                connection=FixedConnection(parent=world.root, child=new_body)
            )
        contacts = detector.check.result().contacts

    assert [contact.distance for contact in contacts] == [
        contact.distance for contact in expected.contacts
    ]
