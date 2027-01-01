import os
import re
import unittest
from copy import deepcopy
from dataclasses import dataclass

import numpy as np
import pytest
import trimesh
from sqlalchemy import select
from importlib.resources import files
from pathlib import Path

from krrood.ormatic.data_access_objects.helper import to_data_access_object
from semantic_digital_twin.adapters.fbx import FBXParser
from semantic_digital_twin.adapters.procthor.procthor_pipelines import (
    dresser_from_body_in_world,
    drawer_from_body_in_world,
    door_from_body_in_world,
)
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.pipeline.pipeline import (
    Step,
    Pipeline,
    BodyFilter,
    CenterLocalGeometryAndPreserveWorldPose,
    BodyFactoryReplace,
)
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Point3Dimensional,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import FixedConnection
from semantic_digital_twin.world_description.geometry import Box, Mesh, Scale, Sphere
from semantic_digital_twin.world_description.inertial_properties import Inertial
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body


class PipelineTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dummy_world = World()
        b1 = Body(name=PrefixedName(name="body1", prefix="krrood_test"))
        b2 = Body(name=PrefixedName(name="body2", prefix="krrood_test"))
        c1 = FixedConnection(
            parent=b1,
            child=b2,
            parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional(),
        )
        with cls.dummy_world.modify_world():
            cls.dummy_world.add_body(body=b1)
            cls.dummy_world.add_body(body=b2)
            cls.dummy_world.add_connection(connection=c1)

        cls.fbx_path = os.path.join(
            Path(files("semantic_digital_twin")).parent.parent,
            "resources",
            "fbx",
            "test_dressers.fbx",
        )

    def test_pipeline_and_step(self):

        @dataclass(kw_only=True)
        class TestStep(Step):
            body_name: PrefixedName

            def _apply(self, world: World) -> World:
                b1 = Body(name=self.body_name)
                world.add_body(body=b1)
                return world

        pipeline = Pipeline(
            steps=[TestStep(body_name=PrefixedName(name="body1", prefix="krrood_test"))]
        )

        dummy_world = World()

        dummy_world = pipeline.apply(world=dummy_world)

        self.assertEqual(len(dummy_world.bodies), 1)
        self.assertEqual(
            dummy_world.root.name, PrefixedName(name="body1", prefix="krrood_test")
        )

    def test_body_filter(self):

        pipeline = Pipeline(
            steps=[
                BodyFilter(
                    condition=lambda x: (
                        x.name == PrefixedName(name="body1", prefix="krrood_test")
                    )
                )
            ]
        )

        filtered_world = pipeline.apply(world=self.dummy_world)
        self.assertEqual(len(filtered_world.bodies), 1)
        self.assertEqual(
            filtered_world.root.name, PrefixedName(name="body1", prefix="krrood_test")
        )

    def test_center_local_geometry_and_preserve_world_pose(self):
        world = FBXParser(file_path=self.fbx_path).create_world()

        original_bounding_boxes = [
            body.collision.bounding_box_collection_at_origin(
                origin=HomogeneousTransformationMatrix3Dimensional(
                    reference_frame=world.root
                )
            ).bounding_boxes[0]
            for body in world.bodies_with_collision
        ]

        original_global_poses = [
            body.global_transform.to_np() for body in world.bodies_with_collision
        ]
        for pose in original_global_poses:
            np.testing.assert_almost_equal(pose, np.eye(4))

        pipeline = Pipeline(steps=[CenterLocalGeometryAndPreserveWorldPose()])

        centered_world = pipeline.apply(world=world)

        centered_global_poses = [
            body.global_transform.to_np()
            for body in centered_world.bodies_with_collision
        ]
        for original, centered in zip(original_global_poses, centered_global_poses):
            assert not np.allclose(original, centered)

        new_bounding_boxes = [
            body.collision.bounding_box_collection_at_origin(
                origin=HomogeneousTransformationMatrix3Dimensional(
                    reference_frame=centered_world.root
                )
            ).bounding_boxes[0]
            for body in centered_world.bodies_with_collision
        ]

        self.assertEqual(original_bounding_boxes, new_bounding_boxes)

    def test_body_replace(self):
        dresser_pattern = re.compile(r"^.*dresser_(?!drawer\b).*$", re.IGNORECASE)
        world = FBXParser(file_path=self.fbx_path).create_world()

        self.assertIsNotNone(world.get_body_by_name(name="dresser_205"))
        self.assertIsNotNone(world.get_body_by_name(name="dresser_217"))
        self.assertFalse(world.semantic_annotations)

        procthor_replace_pipeline = Pipeline(
            steps=[
                BodyFactoryReplace(
                    body_condition=lambda b: (
                        bool(dresser_pattern.fullmatch(b.name.name))
                        and not (
                            "drawer" in b.name.name.lower()
                            or "door" in b.name.name.lower()
                        )
                    ),
                    annotation_creator=dresser_from_body_in_world,
                )
            ]
        )

        replaced_world = procthor_replace_pipeline.apply(world=world)

        self.assertIsNotNone(replaced_world.get_body_by_name(name="dresser_205"))
        self.assertIsNotNone(replaced_world.get_body_by_name(name="dresser_217"))

        self.assertTrue(replaced_world.semantic_annotations)
        self.assertIsNotNone(
            replaced_world.get_semantic_annotation_by_name(name="dresser_205")
        )
        self.assertIsNotNone(
            replaced_world.get_semantic_annotation_by_name(name="dresser_217")
        )

    def test_dresser_from_body(self):
        world = FBXParser(file_path=self.fbx_path).create_world()

        self.assertIsNotNone(dresser := world.get_body_by_name(name="dresser_205"))

        dresser = dresser_from_body_in_world(dresser, world)

        self.assertEqual(dresser.name.name, "dresser_205")

    def test_drawer_from_body(self):
        world = FBXParser(file_path=self.fbx_path).create_world()

        self.assertIsNotNone(
            drawer := world.get_body_by_name(name="dresser_drawer_205_1")
        )

        drawer = drawer_from_body_in_world(drawer, world)

        self.assertEqual(drawer.name.name, "dresser_drawer_205_1")

    def test_door_from_body(self):
        world = FBXParser(file_path=self.fbx_path).create_world()

        self.assertIsNotNone(door := world.get_body_by_name(name="dresser_door_217_1"))

        door = door_from_body_in_world(door, world)

        self.assertEqual(door.name.name, "dresser_door_217_1")


# %% centring the geometry of bodies


@pytest.fixture
def dresser_world() -> World:
    """
    :return: The world of an FBX file whose bodies all have their origin at the root.
    """
    return FBXParser(
        file_path=os.path.join(
            Path(files("semantic_digital_twin")).parent.parent,
            "resources",
            "fbx",
            "test_dressers.fbx",
        )
    ).create_world()


@pytest.fixture
def off_center_world() -> World:
    """
    :return: A world whose body ``lamp`` lies off its origin, collides as a turned mesh
        and a box, is approximated by a sphere, looks like another box, weighs two
        kilograms and carries the body ``bulb``, turned relative to their connection.
    """
    world = World.create_with_root_body()
    turned_mesh = Mesh.from_trimesh(
        mesh=trimesh.creation.box(bounds=((1, 2, 3), (2, 4, 6))),
        origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=4, y=1, yaw=np.pi / 2
        ),
    )
    lamp = Body(
        name=PrefixedName(name="lamp"),
        collision=ShapeCollection(
            shapes=[turned_mesh, _create_unit_box(x=8.0)],
        ),
        visual=ShapeCollection(shapes=[_create_unit_box(x=6.0)]),
        collision_spheres=ShapeCollection(
            shapes=[
                Sphere(
                    radius=0.5,
                    origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                        x=8.0
                    ),
                )
            ]
        ),
        inertial=Inertial(mass=2.0, center_of_mass=Point3Dimensional(5.0, 1.0, 2.0)),
    )
    bulb = Body(
        name=PrefixedName(name="bulb"),
        collision=ShapeCollection(shapes=[_create_unit_box(x=-3.0)]),
    )
    with world.modify_world():
        for parent, child in ((world.root, lamp), (lamp, bulb)):
            world.add_connection(
                connection=FixedConnection(
                    parent=parent,
                    child=child,
                    parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                        x=1, yaw=0.5, reference_frame=parent
                    ),
                    connection_T_child_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                        y=2, roll=0.5, child_frame=child
                    ),
                )
            )
    return world


def _create_unit_box(*, x: float) -> Box:
    """
    :param x: The position of the box along the x axis of its body.
    :return: A box with edges of one meter.
    """
    return Box(
        origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(x=x),
        scale=Scale(x=1, y=1, z=1),
    )


def _shape_bounds(world: World) -> dict[str, np.ndarray]:
    """
    :param world: The world to read.
    :return: The corners of the bounding box of every visual and collision shape and
        every collision sphere, relative to the root, by the name of the body.
    """
    return {
        body.name.name: np.array(
            [
                shape.mesh_in_frame(target_frame=world.root).bounds
                for shape in [*body.visual, *body.collision, *body.collision_spheres]
            ]
        )
        for body in world.bodies
    }


def _assert_same_shape_bounds(actual: World, expected: dict[str, np.ndarray]) -> None:
    """
    :param actual: The world whose shapes are compared.
    :param expected: What :func:`_shape_bounds` returns for that world.
    """
    actual_bounds = _shape_bounds(actual)
    assert actual_bounds.keys() == expected.keys()
    for name, bounds in expected.items():
        np.testing.assert_allclose(actual_bounds[name], bounds, atol=1e-5, err_msg=name)


def test_a_copy_of_a_centered_world_has_the_same_geometry(dresser_world):
    expected = _shape_bounds(dresser_world)

    CenterLocalGeometryAndPreserveWorldPose().apply(world=dresser_world)

    _assert_same_shape_bounds(deepcopy(dresser_world), expected)


def test_a_centered_world_keeps_its_geometry_in_the_database(
    dresser_world, in_memory_session_maker
):
    from semantic_digital_twin.orm.ormatic_interface import WorldMappingDAO

    expected = _shape_bounds(dresser_world)
    CenterLocalGeometryAndPreserveWorldPose().apply(world=dresser_world)

    with in_memory_session_maker() as session:
        session.add(to_data_access_object(source_object=dresser_world))
        session.commit()
    with in_memory_session_maker() as session:
        stored_world = session.scalar(select(WorldMappingDAO)).from_data_access_object()

    _assert_same_shape_bounds(stored_world, expected)


def test_centering_keeps_every_shape_in_place(off_center_world):
    expected = _shape_bounds(off_center_world)

    CenterLocalGeometryAndPreserveWorldPose().apply(world=off_center_world)

    _assert_same_shape_bounds(off_center_world, expected)


def test_centering_moves_the_origin_to_the_center_of_the_collision_shapes(
    off_center_world,
):
    CenterLocalGeometryAndPreserveWorldPose().apply(world=off_center_world)

    for name in ("lamp", "bulb"):
        body = off_center_world.get_body_by_name(name=name)
        np.testing.assert_allclose(
            body.collision.combined_mesh.bounds.mean(axis=0), np.zeros(3), atol=1e-9
        )


def _lamp_center_of_mass(world: World) -> np.ndarray:
    """
    :param world: A copy of :func:`off_center_world`.
    :return: The center of mass of ``lamp`` relative to the root.
    """
    lamp = world.get_body_by_name(name="lamp")
    root_T_lamp = world.compute_forward_kinematics_np(root=world.root, tip=lamp)
    return root_T_lamp @ lamp.inertial.center_of_mass.to_np()


def test_centering_keeps_the_center_of_mass_in_place(off_center_world):
    expected = _lamp_center_of_mass(off_center_world)

    CenterLocalGeometryAndPreserveWorldPose().apply(world=off_center_world)

    lamp = off_center_world.get_body_by_name(name="lamp")
    assert lamp.inertial.center_of_mass.reference_frame is lamp
    for world in (off_center_world, deepcopy(off_center_world)):
        np.testing.assert_allclose(_lamp_center_of_mass(world), expected, atol=1e-9)


def test_rolling_centering_back_restores_the_bodies(off_center_world):
    lamp = off_center_world.get_body_by_name(name="lamp")
    expected_bounds = _shape_bounds(off_center_world)
    expected_pose = off_center_world.compute_forward_kinematics_np(
        root=off_center_world.root, tip=lamp
    )
    expected_center_of_mass = _lamp_center_of_mass(off_center_world)
    CenterLocalGeometryAndPreserveWorldPose().apply(world=off_center_world)

    off_center_world.rollback_modification_blocks()

    _assert_same_shape_bounds(off_center_world, expected_bounds)
    np.testing.assert_allclose(
        off_center_world.compute_forward_kinematics_np(
            root=off_center_world.root,
            tip=off_center_world.get_body_by_name(name="lamp"),
        ),
        expected_pose,
    )
    np.testing.assert_allclose(
        _lamp_center_of_mass(off_center_world), expected_center_of_mass
    )


if __name__ == "__main__":
    unittest.main()
