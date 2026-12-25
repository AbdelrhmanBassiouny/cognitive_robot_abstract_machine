"""
Bounding boxes whose origin is moved or turned away from its reference frame.
"""

import numpy as np
import pytest
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
    Point3Dimensional,
    Pose3Dimensional,
)
from krrood_spatial_math.spatial_types_2_dimensional import Point2Dimensional

from semantic_digital_twin.datastructures.prefixed_name import PrefixedName
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.geometry import (
    PlanarBoundingBox,
    VolumetricBoundingBox,
)
from semantic_digital_twin.world_description.world_entity import Body

# %% boxes twice as long as wide, one metre from their origin along its x-axis


@pytest.fixture(
    params=[HomogeneousTransformationMatrix3Dimensional, Pose3Dimensional],
    ids=["transformation", "pose"],
)
def turned_origin(
    request,
) -> HomogeneousTransformationMatrix3Dimensional | Pose3Dimensional:
    """
    :return: An origin moved in the plane and turned by a quarter turn about z.
    """
    world = World()
    with world.modify_world():
        world.add_kinematic_structure_entity(
            kinematic_structure_entity=Body(name=PrefixedName(name="map"))
        )
    return request.param.from_xyz_rpy(
        x=10, y=20, yaw=np.pi / 2, reference_frame=world.root
    )


@pytest.fixture
def volumetric_box(turned_origin) -> VolumetricBoundingBox:
    """
    :return: A box covering 8 to 12 along x and 21 to 29 along y of the world's root.
    """
    return VolumetricBoundingBox(
        min_x=1,
        min_y=-2,
        min_z=-1,
        max_x=9,
        max_y=2,
        max_z=1,
        origin=turned_origin,
    )


@pytest.fixture
def planar_box(turned_origin) -> PlanarBoundingBox:
    """
    :return: The outline of :func:`volumetric_box` in the plane.
    """
    return PlanarBoundingBox(min_x=1, min_y=-2, max_x=9, max_y=2, origin=turned_origin)


# %% intersection


def test_a_volumetric_box_intersected_with_itself_is_itself(volumetric_box):
    assert volumetric_box.intersection_with(other=volumetric_box) == volumetric_box


def test_a_planar_box_intersected_with_itself_is_itself(planar_box):
    assert planar_box.intersection_with(other=planar_box) == planar_box


# %% containment


@pytest.mark.parametrize(
    "x, y, is_inside",
    [(10, 28, True), (11, 22, True), (17, 20, False), (10, 19, False)],
)
def test_a_turned_box_contains_the_points_it_covers(
    volumetric_box, planar_box, x, y, is_inside
):
    root = volumetric_box.origin.reference_frame

    assert (
        volumetric_box.contains(point=Point3Dimensional(x, y, 0, reference_frame=root))
        is is_inside
    )
    assert (
        planar_box.contains(point=Point2Dimensional(x, y, reference_frame=root))
        is is_inside
    )


def test_a_box_shrunk_by_more_than_its_size_contains_nothing(volumetric_box):
    shrunk_box = volumetric_box.bloat(y_amount=-3)

    assert not shrunk_box.contains(point=shrunk_box.center)


# %% center


def test_the_center_of_a_turned_box_is_between_the_corners_it_covers(
    volumetric_box, planar_box
):
    np.testing.assert_allclose(volumetric_box.center.to_np()[:3], [10, 25, 0])
    np.testing.assert_allclose(planar_box.center.to_np()[:2], [10, 25])


def test_the_box_of_a_turned_bounding_box_covers_the_same_space(volumetric_box):
    root_T_root = HomogeneousTransformationMatrix3Dimensional(
        reference_frame=volumetric_box.origin.reference_frame
    )

    box = volumetric_box.to_box()

    assert box.scale == volumetric_box.scale
    assert box.local_frame_bounding_box.transform_to_origin(
        reference_T_new_origin=root_T_root
    ) == volumetric_box.transform_to_origin(reference_T_new_origin=root_T_root)
