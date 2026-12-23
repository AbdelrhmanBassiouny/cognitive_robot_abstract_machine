# %% Imports
import tracemalloc

import numpy as np
import pytest
import trimesh
from PIL import Image
from trimesh import Scene
from trimesh.visual import TextureVisuals
from trimesh.visual.material import SimpleMaterial

from semantic_digital_twin.datastructures.camera_resolution import CameraResolution
from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.exceptions import InvalidCameraResolutionError
from semantic_digital_twin.spatial_computations.raytracer import RayTracer
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.testing import ray_test_world
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import FixedConnection
from semantic_digital_twin.world_description.geometry import Box, Mesh, Scale
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import Body


# %% Ray tracing tests
def test_create_segmentation_mask(ray_test_world):
    world, body1, body2, body3, body4 = ray_test_world
    rt = RayTracer(world=world)
    rt.update_scene()

    camera_pose = np.array(
        [
            [1.0, 0.0, 0.0, -2.5],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.2],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )

    world.get_connection(
        parent=world.root, child=body2
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, -1], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body2,
    )

    resolution = CameraResolution(width=256, height=256)
    seg = rt.create_segmentation_mask(
        camera_pose=HomogeneousTransformationMatrix3Dimensional(
            camera_pose, reference_frame=world.root
        ),
        resolution=resolution,
    )
    assert seg.shape == (resolution.width, resolution.height)

    ray_intersections = rt.ray_test(
        origin_points=np.array([1, 0, 1]), target_points=np.array([-1, 0, 1])
    )
    hit = ray_intersections.hit_points
    index = ray_intersections.ray_indices
    body = ray_intersections.bodies
    assert hit is not None
    assert index is not None
    assert body is not None
    assert body1.index in seg
    assert body2.index in seg


def test_create_depth_map(ray_test_world):
    world, body1, body2, body3, body4 = ray_test_world
    rt = RayTracer(world=world)
    rt.update_scene()

    camera_pose = np.array(
        [
            [1.0, 0.0, 0.0, -2.5],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )

    resolution = CameraResolution(width=512, height=512)
    depth_map = rt.create_depth_map(
        camera_pose=HomogeneousTransformationMatrix3Dimensional(
            camera_pose, reference_frame=world.root
        ),
        resolution=resolution,
    )
    assert depth_map is not None
    assert depth_map[0, 0] == -1  # Assuming no objects are hit at the upper left corner
    assert depth_map.shape == (resolution.width, resolution.height)
    assert depth_map.max() <= 2.5
    assert depth_map[depth_map > 0].min() >= 2.375


def test_create_camera_rays_with_rectangular_resolution(ray_test_world):
    world, *_ = ray_test_world
    ray_tracer = RayTracer(world=world)

    camera_pose = np.eye(4, dtype=float)
    camera_pose[:3, 3] = [-2.5, 0.0, 0.0]

    resolution = CameraResolution(width=128, height=64)
    camera_rays = ray_tracer.create_camera_rays(
        camera_pose=HomogeneousTransformationMatrix3Dimensional(
            camera_pose, reference_frame=world.root
        ),
        resolution=resolution,
    )
    ray_origins = camera_rays.origin_points
    ray_directions = camera_rays.direction_vectors
    pixels = camera_rays.pixel_coordinates

    assert ray_origins.shape == (resolution.width * resolution.height, 3)
    assert ray_directions.shape == (resolution.width * resolution.height, 3)
    assert pixels.shape == (resolution.width * resolution.height, 2)
    assert set(pixels[:, 0]) == set(range(resolution.width))
    assert set(pixels[:, 1]) == set(range(resolution.height))


def test_create_segmentation_mask_with_rectangular_resolution(ray_test_world):
    world, *_ = ray_test_world
    ray_tracer = RayTracer(world=world)

    camera_pose = np.array(
        [
            [1.0, 0.0, 0.0, -2.5],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.2],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )

    resolution = CameraResolution(width=128, height=64)
    segmentation_mask = ray_tracer.create_segmentation_mask(
        camera_pose=HomogeneousTransformationMatrix3Dimensional(
            camera_pose, reference_frame=world.root
        ),
        resolution=resolution,
    )

    assert segmentation_mask.shape == (resolution.width, resolution.height)


def test_create_depth_map_with_rectangular_resolution(ray_test_world):
    world, *_ = ray_test_world
    ray_tracer = RayTracer(world=world)

    camera_pose = np.array(
        [
            [1.0, 0.0, 0.0, -2.5],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )

    resolution = CameraResolution(width=128, height=64)
    depth_map = ray_tracer.create_depth_map(
        camera_pose=HomogeneousTransformationMatrix3Dimensional(
            camera_pose, reference_frame=world.root
        ),
        resolution=resolution,
    )

    assert depth_map.shape == (resolution.width, resolution.height)


def test_camera_resolution_defaults_to_square_resolution():
    resolution = CameraResolution()

    assert resolution == CameraResolution(width=512, height=512)


@pytest.mark.parametrize(
    ("width", "height"),
    [(0, 64), (-1, 64), (64, 0), (64, -1)],
)
def test_non_positive_camera_resolution_raises_domain_exception(width, height):
    with pytest.raises(InvalidCameraResolutionError):
        CameraResolution(width=width, height=height)


def test_ray_test(ray_test_world):
    world, body1, body2, body3, body4 = ray_test_world
    rt = RayTracer(world=world)
    rt.update_scene()

    ray_intersections = rt.ray_test(
        origin_points=np.array([1, 0, 0.1]), target_points=np.array([-1, 0, 0.1])
    )
    hit = ray_intersections.hit_points
    index = ray_intersections.ray_indices
    body = ray_intersections.bodies
    assert hit is not None
    assert index is not None
    assert body is not None
    assert body1 in body

    # Test with a ray that does not hit any object
    ray_intersections = rt.ray_test(
        origin_points=np.array([10, 10, 10]), target_points=np.array([20, 20, 20])
    )
    hit = ray_intersections.hit_points
    index = ray_intersections.ray_indices
    body = ray_intersections.bodies
    assert not np.any(hit)
    assert not np.any(index)
    assert not np.any(body)


def test_ray_test_batch(ray_test_world):
    world, body1, body2, body3, body4 = ray_test_world
    world.get_connection(
        parent=world.root, child=body1
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, 1], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body1,
    )
    world.get_connection(
        parent=world.root, child=body2
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, -1], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body2,
    )

    rt = RayTracer(world=world)
    rt.update_scene()

    rays = np.array([[1, 1, 0.1], [-1, 1, 0.1]])
    targets = np.array([[1, -1, 0.1], [-1, -1, 0.1]])

    ray_intersections = rt.ray_test(origin_points=rays, target_points=targets)
    hits = ray_intersections.hit_points
    indices = ray_intersections.ray_indices
    bodies = ray_intersections.bodies
    assert hits is not None
    assert indices is not None
    assert bodies is not None
    assert len(hits) == len(rays)
    assert len(indices) == len(rays)
    assert len(bodies) == len(rays)
    # Test return
    assert bodies[0] == body1
    assert bodies[1] == body2


def test_min_distance(ray_test_world):
    world, body1, body2, body3, body4 = ray_test_world
    world.get_connection(
        parent=world.root, child=body1
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, 0.5], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body1,
    )
    world.get_connection(
        parent=world.root, child=body2
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, -1], [0, 1, 0, 0], [0, 0, 1, 10], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body2,
    )

    rt = RayTracer(world=world)
    rt.update_scene()

    rays = np.array([[0, 0, 0.1], [-1, 0, 0.1]])
    targets = np.array([[1, 0, 0.1], [1, 0, 0.1]])

    ray_intersections = rt.ray_test(
        origin_points=rays, target_points=targets, min_distance=1
    )
    hits = ray_intersections.hit_points
    indices = ray_intersections.ray_indices
    bodies = ray_intersections.bodies

    assert len(hits) == 1
    assert bodies[0] == body1


def test_max_distance(ray_test_world):
    world, body1, body2, body3, body4 = ray_test_world
    world.get_connection(
        parent=world.root, child=body1
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, 1.5], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body1,
    )
    world.get_connection(
        parent=world.root, child=body2
    ).origin = HomogeneousTransformationMatrix3Dimensional(
        np.array([[1, 0, 0, -1], [0, 1, 0, 0], [0, 0, 1, 10], [0, 0, 0, 1]]),
        reference_frame=world.root,
        child_frame=body2,
    )

    rt = RayTracer(world=world)
    rt.update_scene()

    rays = np.array([[0, 0, 0.1], [-1, 0, 0.1]])
    targets = np.array([[2, 0, 0.1], [2, 0, 0.1]])

    ray_intersections = rt.ray_test(origin_points=rays, target_points=targets)
    hits = ray_intersections.hit_points
    indices = ray_intersections.ray_indices
    bodies = ray_intersections.bodies

    assert len(hits) == 2

    ray_intersections = rt.ray_test(
        origin_points=rays, target_points=targets, max_distance=1
    )
    hits = ray_intersections.hit_points
    indices = ray_intersections.ray_indices
    bodies = ray_intersections.bodies

    assert len(hits) == 0


# %% following the changes of the world model


def _add_unit_box(world: World, name: PrefixedName, y: float) -> Body:
    """
    Fix a body with a unit box to the root of a world.

    :param world: The world the body is added to.
    :param name: The name of the body.
    :param y: Where the box lies along the y axis of the world.
    :return: The added body.
    """
    body = Body(
        name=name,
        collision=ShapeCollection(
            shapes=[
                Box(
                    origin=HomogeneousTransformationMatrix3Dimensional(),
                    scale=Scale(x=1.0, y=1.0, z=1.0),
                )
            ]
        ),
    )
    with world.modify_world():
        world.add_connection(
            connection=FixedConnection(
                parent=world.root,
                child=body,
                parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    y=y, reference_frame=world.root
                ),
            )
        )
    return body


def _bodies_hit_along_x(ray_tracer: RayTracer, y: float) -> list[Body]:
    """
    :param ray_tracer: The ray tracer that casts the ray.
    :param y: Where the ray lies along the y axis of the world.
    :return: The bodies a ray along the x axis hits first.
    """
    return ray_tracer.ray_test(
        origin_points=np.array([-5.0, y, 0.0]), target_points=np.array([0.0, y, 0.0])
    ).bodies


def test_a_body_whose_name_is_part_of_another_name_is_hit():
    world = World.create_with_root_body()
    teacup = _add_unit_box(world, PrefixedName(name="teacup"), y=0.0)
    ray_tracer = RayTracer(world=world)

    cup = _add_unit_box(world, PrefixedName(name="cup"), y=5.0)

    assert _bodies_hit_along_x(ray_tracer, y=0.0) == [teacup]
    assert _bodies_hit_along_x(ray_tracer, y=5.0) == [cup]


def test_bodies_that_differ_only_in_their_prefix_are_both_hit():
    world = World.create_with_root_body()
    left = _add_unit_box(world, PrefixedName(name="base", prefix="left"), y=0.0)
    right = _add_unit_box(world, PrefixedName(name="base", prefix="right"), y=5.0)

    ray_tracer = RayTracer(world=world)

    assert _bodies_hit_along_x(ray_tracer, y=0.0) == [left]
    assert _bodies_hit_along_x(ray_tracer, y=5.0) == [right]


def test_a_removed_body_is_no_longer_hit():
    world = World.create_with_root_body()
    cup = _add_unit_box(world, PrefixedName(name="cup"), y=0.0)
    ray_tracer = RayTracer(world=world)
    assert _bodies_hit_along_x(ray_tracer, y=0.0) == [cup]

    with world.modify_world():
        world.remove_kinematic_structure_entity(kinematic_structure_entity=cup)
    plate = _add_unit_box(world, PrefixedName(name="plate"), y=5.0)

    assert _bodies_hit_along_x(ray_tracer, y=0.0) == []
    assert _bodies_hit_along_x(ray_tracer, y=5.0) == [plate]


def test_a_body_is_hit_where_its_replaced_collision_geometry_lies():
    world = World.create_with_root_body()
    body = _add_unit_box(world, PrefixedName(name="body"), y=0.0)
    ray_tracer = RayTracer(world=world)

    shapes = ShapeCollection(
        shapes=[
            Box(
                origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(y=y),
                scale=Scale(x=1.0, y=1.0, z=1.0),
            )
            for y in (5.0, 10.0)
        ]
    )
    with world.modify_world():
        body.update_shapes(visual=shapes, collision=shapes)

    assert _bodies_hit_along_x(ray_tracer, y=0.0) == []
    assert _bodies_hit_along_x(ray_tracer, y=5.0) == [body]
    assert _bodies_hit_along_x(ray_tracer, y=10.0) == [body]


def test_the_scene_stays_complete_while_another_one_is_built(monkeypatch):
    world = World.create_with_root_body()
    _add_unit_box(world, PrefixedName(name="cup"), y=0.0)
    ray_tracer = RayTracer(world=world)
    nodes_before = list(ray_tracer.scene.graph.nodes_geometry)
    nodes_while_building = []
    add_geometry = Scene.add_geometry

    def record_nodes_and_add_geometry(scene: Scene, *args, **kwargs) -> str:
        nodes_while_building.append(list(ray_tracer.scene.graph.nodes_geometry))
        return add_geometry(scene, *args, **kwargs)

    monkeypatch.setattr(Scene, "add_geometry", record_nodes_and_add_geometry)
    _add_unit_box(world, PrefixedName(name="plate"), y=5.0)
    ray_tracer.update_scene()

    assert nodes_while_building == [nodes_before, nodes_before]


def test_a_ray_in_a_world_without_collision_geometry_hits_nothing():
    ray_tracer = RayTracer(world=World.create_with_root_body())

    assert _bodies_hit_along_x(ray_tracer, y=0.0) == []


# %% casting rays into a textured world

TEXTURE_SIZE = 1024
"""
The edge length, in pixels, of the texture painted on each box of a textured world.
"""


def _textured_box_body(name: str, seed: int) -> Body:
    """
    :return: A body whose collision mesh is a unit box painted with a texture of its
        own.
    """
    body = Body(name=PrefixedName(name=name))
    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    generator = np.random.default_rng(seed)
    box.visual = TextureVisuals(
        uv=generator.random((len(box.vertices), 2)),
        material=SimpleMaterial(
            image=Image.fromarray(
                generator.integers(
                    0, 255, (TEXTURE_SIZE, TEXTURE_SIZE, 3), dtype=np.uint8
                )
            )
        ),
    )
    body.collision = ShapeCollection(
        shapes=[
            Mesh.from_trimesh(
                mesh=box,
                origin=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                    reference_frame=body
                ),
            )
        ],
        reference_frame=body,
    )
    return body


@pytest.fixture
def textured_world() -> World:
    """
    :return: A world of two textured boxes standing 2 m apart along x.
    """
    world = World()
    root = Body(name=PrefixedName(name="root"))
    with world.modify_world():
        world.add_kinematic_structure_entity(kinematic_structure_entity=root)
        for index in range(2):
            box = _textured_box_body(f"box_{index}", seed=index)
            world.add_connection(
                connection=FixedConnection(
                    parent=root,
                    child=box,
                    parent_T_connection_expression=HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
                        x=2.0 * index, reference_frame=root
                    ),
                )
            )
    return world


def test_a_ray_hits_the_textured_box_it_points_at(textured_world):
    ray_tracer = RayTracer(world=textured_world)

    ray_intersections = ray_tracer.ray_test(
        origin_points=np.array([2.0, 0.0, 2.0]),
        target_points=np.array([2.0, 0.0, -2.0]),
    )

    assert ray_intersections.bodies == [textured_world.get_body_by_name(name="box_1")]


def test_casting_rays_does_not_decode_the_textures_of_the_world(textured_world):
    """
    A ray only meets geometry, so casting it must not unpack a texture.
    """
    ray_tracer = RayTracer(world=textured_world)
    origins = np.array([[x, 0.0, 2.0] for x in np.linspace(-1.0, 3.0, 50)])
    targets = origins - np.array([0.0, 0.0, 4.0])

    tracemalloc.start()
    ray_tracer.ray_test(origin_points=origins, target_points=targets)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert peak < TEXTURE_SIZE * TEXTURE_SIZE * 3
