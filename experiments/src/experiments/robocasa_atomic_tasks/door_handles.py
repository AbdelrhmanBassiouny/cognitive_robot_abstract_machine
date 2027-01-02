"""
Giving the doors of a RoboCasa kitchen a handle of their own, which RoboCasa models as
part of the door's shape.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import trimesh
from numpy.typing import NDArray

from experiments.robocasa_atomic_tasks.exceptions import DoorHasNoHandle
from semantic_digital_twin.part_finding.locating import LocatedFacesFinder
from semantic_digital_twin.part_finding.splitting import PartSplitter
from semantic_digital_twin.pipeline.mesh_decomposition.base import MeshDecomposer
from semantic_digital_twin.pipeline.mesh_decomposition.vhacd import VHACDMeshDecomposer
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Door,
    Handle,
)
from semantic_digital_twin.world_description.geometry import Shape
from semantic_digital_twin.world_description.shape_collection import ShapeCollection

# %% splitting a door's handle off


@dataclass(kw_only=True)
class RoboCasaDoorHandleSplitter:
    """
    Splits the handle off a RoboCasa door into a body annotated as the door's handle.

    The handle is what the door's look has around its bar, the collision shape furthest
    off the door's panel. The door stays solid wherever RoboCasa has it solid, also
    where its look has a gap.
    """

    margin: float = 0.01
    """
    How far outside the handle's bar a face of the door's look may reach and still
    belong to the handle, in meters.
    """

    decomposer: MeshDecomposer = field(
        default_factory=lambda: VHACDMeshDecomposer(max_convex_hulls=32)
    )
    """
    Gives the handle and the rest of the door collision shapes from their looks.
    """

    def ensure_handle(self, *, door: Door) -> Handle:
        """
        :param door: A door of a RoboCasa kitchen.
        :return: The door's handle, split off first if the door has none yet.
        :raises DoorHasNoHandle: If none of the door's shapes is a handle.
        """
        if door.handle is None and self.split_handle_off(door=door) is None:
            raise DoorHasNoHandle(door=door)
        return door.handle

    def split_handle_off(self, *, door: Door) -> Handle | None:
        """
        :param door: A door of a RoboCasa kitchen.
        :return: The door's new handle; ``None`` if the door has a handle already or
            no shape of it stands off its panel.
        """
        if door.handle is not None:
            return None
        face_centers = self.handle_face_centers(door=door)
        if face_centers is None:
            return None
        bar = self.handle_bar(door=door)
        solid_door = [shape for shape in door.root.collision if shape is not bar]
        handle = PartSplitter(
            part_type=Handle,
            finder=LocatedFacesFinder(face_centers=face_centers),
            decomposer=self.decomposer,
        ).split(whole=door)
        if handle is None:
            return None
        with door.root._world.modify_world():
            door.root.update_shapes(
                visual=door.root.visual,
                collision=ShapeCollection(
                    shapes=[*door.root.collision, *solid_door],
                    reference_frame=door.root,
                ),
            )
        return handle

    def handle_face_centers(self, *, door: Door) -> NDArray[np.float64] | None:
        """
        :param door: A door of a RoboCasa kitchen.
        :return: The centers of the faces of the door's look that belong to its handle,
            in the door's frame; ``None`` if no shape of it stands off its panel.
        """
        bar = self.handle_bar(door=door)
        if bar is None:
            return None
        look = door.root.visual.combined_mesh
        corners = trimesh.transform_points(
            look.vertices, np.linalg.inv(bar.origin.to_np())
        )
        lower, upper = bar.mesh.bounds
        around_the_bar = (
            (corners >= lower - self.margin) & (corners <= upper + self.margin)
        ).all(axis=1)
        return look.triangles_center[around_the_bar[look.faces].all(axis=1)]

    def handle_bar(self, *, door: Door) -> Shape | None:
        """
        :param door: A door of a RoboCasa kitchen.
        :return: The door's collision shape whose middle lies furthest off its panel,
            the shape with the largest face, among those that leave a gap to it; ``None``
            if none does.
        """
        shapes = door.root.collision.shapes
        panel = max(shapes, key=lambda shape: np.prod(np.sort(shape.mesh.extents)[1:]))
        thin_side = np.argmin(panel.mesh.extents)
        panel_T_door = np.linalg.inv(panel.origin.to_np())
        bar, furthest_distance = None, 0.0
        for shape in shapes:
            depths = trimesh.transform_points(
                shape.mesh.vertices, panel_T_door @ shape.origin.to_np()
            )[:, thin_side]
            nearest_distance = max(depths.min(), -depths.max())
            distance = abs(depths.min() + depths.max()) / 2
            leaves_a_gap = nearest_distance > panel.mesh.extents[thin_side] / 2
            if leaves_a_gap and distance > furthest_distance:
                bar, furthest_distance = shape, distance
        return bar
