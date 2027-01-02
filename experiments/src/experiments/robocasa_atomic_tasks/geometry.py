"""
Frames, rays and bounding boxes in the world's root frame, as the tasks reason about
where things are.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from scipy.spatial import ConvexHull

from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.connections import ActiveConnection1DOF
from semantic_digital_twin.world_description.geometry import CoordinateBounds
from semantic_digital_twin.world_description.world_entity import (
    Body,
    KinematicStructureEntity,
)

# %% frames


@dataclass
class ApproachFrame:
    """
    A frame whose x-axis points along the way a gripper comes in and whose y-axis along
    the way its fingers close.
    """

    position: np.ndarray
    """
    The origin of the frame.
    """

    approach: np.ndarray
    """
    The direction the x-axis points in.
    """

    closing: np.ndarray
    """
    The direction the y-axis points in, square to :attr:`approach`.
    """

    def in_reference_frame(
        self, reference_frame: KinematicStructureEntity
    ) -> HomogeneousTransformationMatrix3Dimensional:
        """
        :param reference_frame: The frame :attr:`position`, :attr:`approach` and
            :attr:`closing` are given in.
        :return: The frame.
        """
        x_axis = np.asarray(self.approach, dtype=float)
        y_axis = np.asarray(self.closing, dtype=float)
        x_axis = x_axis / np.linalg.norm(x_axis)
        y_axis = y_axis / np.linalg.norm(y_axis)
        matrix = np.eye(4)
        matrix[:3, 0] = x_axis
        matrix[:3, 1] = y_axis
        matrix[:3, 2] = np.cross(x_axis, y_axis)
        matrix[:3, 3] = self.position
        return HomogeneousTransformationMatrix3Dimensional(
            matrix, reference_frame=reference_frame
        )


# %% rays


@dataclass
class Ray:
    """
    A line through a point along a direction.
    """

    point: np.ndarray
    """
    A point the ray passes through.
    """

    direction: np.ndarray
    """
    The direction it runs in.
    """

    def entry_into(
        self, bounds: CoordinateBounds, parallel_tolerance: float = 1e-9
    ) -> np.ndarray:
        """
        :param bounds: A box that holds :attr:`point`.
        :param parallel_tolerance: How small a component of :attr:`direction` counts
            as running parallel to the box's sides along that axis.
        :return: Where the ray enters the box before reaching :attr:`point`.
        """
        with np.errstate(divide="ignore"):
            steps = np.where(
                self.direction > parallel_tolerance,
                (self.point - bounds.lower) / self.direction,
                np.where(
                    self.direction < -parallel_tolerance,
                    (self.point - bounds.upper) / self.direction,
                    np.inf,
                ),
            )
        return self.point - self.direction * float(np.min(steps))

    def distance_to(self, point: np.ndarray) -> float:
        """
        :param point: A point, in the frame the ray is given in.
        :return: How far the point lies from the line the ray runs along.
        """
        direction = self.direction / np.linalg.norm(self.direction)
        offset = point - self.point
        return float(np.linalg.norm(offset - (offset @ direction) * direction))


# %% footprints


@dataclass(kw_only=True)
class HorizontalFootprint:
    """
    The shape of a body's collision geometry seen from straight above: its middle and
    the horizontal directions it is longest and narrowest along, in the world's root
    frame.
    """

    middle: np.ndarray
    """
    The middle of the box bounding the geometry along :attr:`long_axis`,
    :attr:`narrow_axis` and the vertical.
    """

    long_axis: np.ndarray
    """
    The horizontal unit vector along which the geometry spreads the most.
    """

    narrow_axis: np.ndarray
    """
    The horizontal unit vector square to :attr:`long_axis`.
    """

    length: float
    """
    How far the geometry reaches along :attr:`long_axis`, in metres.
    """

    width: float
    """
    How far the geometry reaches along :attr:`narrow_axis`, in metres.
    """

    @classmethod
    def from_body(cls, body: Body) -> HorizontalFootprint:
        """
        :param body: A body with collision geometry, where it is now.
        :return: Its footprint, with the axes found by the principal components of its
            vertices' horizontal positions.
        """
        vertices = cls._vertices_of(body=body)
        horizontal = vertices[:, :2] - vertices[:, :2].mean(axis=0)
        _, axes = np.linalg.eigh(np.cov(horizontal.T))
        return cls._measured_along(
            vertices=vertices, long_axis=axes[:, 1], narrow_axis=axes[:, 0]
        )

    @classmethod
    def along_each_side(cls, *, body: Body) -> list[HorizontalFootprint]:
        """
        :param body: A body with collision geometry, where it is now.
        :return: Its footprint measured along each side of its convex outline seen from
            above, the narrowest first. Across no other horizontal direction is the
            body narrower.
        """
        vertices = cls._vertices_of(body=body)
        footprints = [
            cls._measured_along(
                vertices=vertices,
                long_axis=np.array([-normal[1], normal[0]]),
                narrow_axis=normal,
            )
            for normal in ConvexHull(vertices[:, :2]).equations[:, :2]
        ]
        return sorted(footprints, key=lambda footprint: footprint.width)

    @staticmethod
    def _vertices_of(*, body: Body) -> np.ndarray:
        """
        :param body: A body with collision geometry.
        :return: The vertices of that geometry in the world's root frame.
        """
        return trimesh.transformations.transform_points(
            body.collision.combined_mesh.vertices, body.global_pose.to_np()
        )

    @classmethod
    def _measured_along(
        cls, *, vertices: np.ndarray, long_axis: np.ndarray, narrow_axis: np.ndarray
    ) -> HorizontalFootprint:
        """
        :param vertices: The vertices of a body in the world's root frame.
        :param long_axis: The horizontal part of :attr:`long_axis`.
        :param narrow_axis: The horizontal part of :attr:`narrow_axis`.
        :return: The footprint of the body along these axes.
        """
        long_axis = np.append(long_axis, 0.0)
        narrow_axis = np.append(narrow_axis, 0.0)
        along_long, along_narrow = vertices @ long_axis, vertices @ narrow_axis
        middle = (along_long.max() + along_long.min()) / 2 * long_axis + (
            along_narrow.max() + along_narrow.min()
        ) / 2 * narrow_axis
        middle[2] = (vertices[:, 2].max() + vertices[:, 2].min()) / 2
        return cls(
            middle=middle,
            long_axis=long_axis,
            narrow_axis=narrow_axis,
            length=float(np.ptp(along_long)),
            width=float(np.ptp(along_narrow)),
        )


# %% bodies


@dataclass
class BodyBounds:
    """
    The boxes bounding the collision geometry of the world's bodies, axis-aligned in the
    world's root frame.
    """

    world: World
    """
    The world the bodies belong to.
    """

    def of_body(self, body: Body) -> CoordinateBounds:
        """
        :param body: A body with collision geometry.
        :return: The box bounding its own collision geometry.
        """
        return (
            body.collision.bounding_box_collection_in_frame(
                reference_frame=self.world.root
            )
            .bounding_box()
            .to_array_bounds()
        )

    def center_of(self, body: Body) -> np.ndarray:
        """
        :param body: A body with collision geometry.
        :return: The centre of the box bounding its own collision geometry.
        """
        bounds = self.of_body(body)
        return (bounds.lower + bounds.upper) / 2

    def of_branch(self, body: Body, rigidly_attached: bool = False) -> CoordinateBounds:
        """
        :param body: A body with collision geometry, or with collision geometry below
            it.
        :param rigidly_attached: Whether only what is fixed to the body is bounded,
            leaving out what hangs from a joint below it.
        :return: The box bounding the body and everything below it.
        """
        below = self.world.compute_descendent_child_kinematic_structure_entities(
            kinematic_structure_entity=body
        )
        if rigidly_attached:
            joint = self.joint_above(body)
            below = [part for part in below if self.joint_above(part) is joint]
        boxes = [
            self.of_body(part)
            for part in [body, *below]
            if isinstance(part, Body) and part.has_collision()
        ]
        return CoordinateBounds(
            lower=np.min([box.lower for box in boxes], axis=0),
            upper=np.max([box.upper for box in boxes], axis=0),
        )

    def distance_to_nearest_shape(self, body: Body, point: np.ndarray) -> float:
        """
        :param body: A body with collision geometry.
        :param point: A point in the world's root frame.
        :return: How far the point lies from the nearest of the boxes bounding the
            body's own collision shapes one by one; 0 inside one of them.
        """
        return min(
            float(np.linalg.norm(point - np.clip(point, bounds.lower, bounds.upper)))
            for bounds in (
                box.to_array_bounds()
                for box in body.collision.bounding_box_collection_in_frame(
                    reference_frame=self.world.root
                ).bounding_boxes
            )
        )

    def distance_to(self, body: Body, point: np.ndarray) -> float:
        """
        :param body: A body with collision geometry, or with collision geometry below
            it.
        :param point: A point in the world's root frame.
        :return: How far the point lies from the box bounding the body and everything
            below it; 0 inside the box.
        """
        box = self.of_branch(body)
        return float(np.linalg.norm(point - np.clip(point, box.lower, box.upper)))

    @staticmethod
    def joint_above(body: KinematicStructureEntity) -> ActiveConnection1DOF | None:
        """
        :param body: A body of the world.
        :return: The nearest joint of one degree of freedom above the body, if any.
        """
        entity = body
        while entity.parent_connection is not None:
            if isinstance(entity.parent_connection, ActiveConnection1DOF):
                return entity.parent_connection
            entity = entity.parent_connection.parent
        return None
