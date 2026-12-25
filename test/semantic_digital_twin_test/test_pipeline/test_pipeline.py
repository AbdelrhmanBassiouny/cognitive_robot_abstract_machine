import os
import re
import unittest
from dataclasses import dataclass

import numpy as np
import pytest
import trimesh
from importlib.resources import files
from pathlib import Path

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
    Vector3Dimensional,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import (
    FixedConnection,
    ScrewAxisConnection,
)
from semantic_digital_twin.world_description.geometry import Mesh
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


# %% centring the geometry of a body on a joint


@pytest.fixture
def door_world() -> World:
    """
    :return: A world with a ``door`` that turns about its left edge, where its origin
        is, and carries a ``handle``.
    """
    world = World.create_with_root_body()
    door, handle = (
        Body(
            name=PrefixedName(name=name),
            collision=ShapeCollection(
                shapes=[Mesh.from_trimesh(mesh=trimesh.creation.box(bounds=bounds))]
            ),
        )
        for name, bounds in (
            ("door", ((0, 0, 0), (1, 0.1, 2))),
            ("handle", ((0, 0, 0), (0.1, 0.2, 0.1))),
        )
    )
    with world.modify_world():
        world.add_connection(
            connection=ScrewAxisConnection.create_with_dofs(
                world=world,
                parent=world.root,
                child=door,
                screw_axis=ScrewAxisConnection.create_revolute_screw_axis(
                    axis=Vector3Dimensional.Z()
                ),
                parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=1
                ),
            )
        )
        world.add_connection(
            connection=FixedConnection(
                parent=door,
                child=handle,
                parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    x=0.8, y=0.1, z=1
                ),
            )
        )
    return world


def door_and_handle_bounds(world: World, *, door_angle: float) -> list[np.ndarray]:
    """
    :param world: A copy of :func:`door_world`.
    :param door_angle: The angle to turn the door to.
    :return: The bounds of the door and of the handle at that angle, relative to the
        root.
    """
    door = world.get_body_by_name(name="door")
    door.parent_connection.position = door_angle
    return [
        body.collision[0].mesh_in_frame(target_frame=world.root).bounds
        for body in (door, world.get_body_by_name(name="handle"))
    ]


@pytest.mark.parametrize("angle_when_centered", [0.0, np.pi / 3])
@pytest.mark.parametrize("angle_afterwards", [0.0, np.pi / 3, np.pi / 2])
def test_a_centered_body_still_turns_about_its_joint(
    door_world, angle_when_centered, angle_afterwards
):
    expected = door_and_handle_bounds(door_world, door_angle=angle_afterwards)
    door_and_handle_bounds(door_world, door_angle=angle_when_centered)

    CenterLocalGeometryAndPreserveWorldPose().apply(world=door_world)

    np.testing.assert_allclose(
        door_and_handle_bounds(door_world, door_angle=angle_afterwards),
        expected,
        atol=1e-6,
    )


if __name__ == "__main__":
    unittest.main()
