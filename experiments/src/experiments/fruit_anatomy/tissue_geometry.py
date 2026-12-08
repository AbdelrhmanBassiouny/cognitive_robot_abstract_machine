"""
The solids the tissues of a fruit are shaped as: closed triangle meshes in the frame of
their fruit, an egg-like solid of revolution for most fruits and a bent tube for a
banana, each of which can be hollowed into the shell of a peel.
"""

from __future__ import annotations

# %% Imports

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace

import numpy as np
import trimesh
from typing_extensions import Self

# %% Resolution


@dataclass(kw_only=True)
class MeshResolution:
    """
    How finely a solid is divided into triangles.
    """

    sections: int = 64
    """
    The number of vertices on each ring around the solid's axis.
    """

    rings: int = 48
    """
    The number of rings from one end of the solid to the other.
    """


# %% Poses


@dataclass(kw_only=True)
class TissuePose:
    """
    Where a tissue lies in the frame of its fruit: turned so its own axis lies along x
    when the fruit lies on its side, then moved to its position.
    """

    position: tuple[float, float, float] = (0.0, 0.0, 0.0)
    """
    Where the tissue's origin lies, in metres.
    """

    axis_along_x: bool = False
    """
    Whether the tissue's own vertical axis is turned to lie along x.
    """

    @classmethod
    def around_axis(cls, *, distance: float, angle: float, height: float) -> Self:
        """
        :param distance: How far from the fruit's axis, in metres.
        :param angle: The angle about the axis, in radians.
        :param height: The height along the axis, in metres.
        :return: The pose at that distance, angle and height.
        """
        return cls(
            position=(distance * math.cos(angle), distance * math.sin(angle), height)
        )

    def apply(self, *, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """
        :param mesh: A tissue's surface around its own origin, which it changes.
        :return: The surface in this pose.
        """
        if self.axis_along_x:
            mesh.apply_transform(
                trimesh.transformations.rotation_matrix(
                    angle=math.pi / 2, direction=[0.0, 1.0, 0.0]
                )
            )
        mesh.apply_translation(self.position)
        return mesh


# %% Solids


@dataclass(kw_only=True)
class TissueSolid(ABC):
    """
    A closed solid a tissue of a fruit is shaped as, in the frame of its fruit.
    """

    resolution: MeshResolution = field(default_factory=MeshResolution)
    """
    How finely the solid is divided into triangles.
    """

    @abstractmethod
    def to_trimesh(self) -> trimesh.Trimesh:
        """
        :return: The solid's closed surface, its normals pointing outward.
        """

    @abstractmethod
    def shrunk(self, *, depth: float) -> TissueSolid:
        """
        :param depth: How far below this solid's surface the new surface lies, in
            metres.
        :return: The solid whose surface lies ``depth`` below this one's.
        """

    def posed(self, *, pose: TissuePose) -> trimesh.Trimesh:
        """
        :param pose: Where the solid lies in the frame of its fruit.
        :return: The solid's closed surface in that pose.
        """
        return pose.apply(mesh=self.to_trimesh())

    def shell(self, *, thickness: float) -> trimesh.Trimesh:
        """
        :param thickness: The thickness of the shell, in metres.
        :return: The shell between this solid's surface and the surface ``thickness``
            below it, as both surfaces with the inner one facing inward.
        """
        inner = self.shrunk(depth=thickness).to_trimesh()
        inner.invert()
        return trimesh.util.concatenate([self.to_trimesh(), inner])


@dataclass(kw_only=True)
class RevolvedSolid(TissueSolid):
    """
    An egg-like solid of revolution about the z axis of its frame, centred on its
    origin: a sphere, a spheroid, or a shape wider at one end than the other.
    """

    radius: float
    """
    The largest distance of the surface from the axis at the solid's equator, in metres.
    """

    half_height: float
    """
    Half the solid's extent along its axis, in metres.
    """

    taper: float = 0.0
    """
    How much wider the top half is than the bottom half, from -1 to 1: positive widens
    the top, as on a strawberry, negative widens the bottom, as on an avocado.
    """

    def outline(self) -> np.ndarray:
        """
        :return: The solid's outline from its top to its bottom pole, as rows of the
            distance from the axis and the height.
        """
        polar_angles = np.linspace(0.0, math.pi, self.resolution.rings)
        heights = self.half_height * np.cos(polar_angles)
        radii = (
            self.radius
            * np.sin(polar_angles)
            * (1.0 + self.taper * np.cos(polar_angles))
        )
        radii[0] = radii[-1] = 0.0
        return np.column_stack([radii, heights])

    def to_trimesh(self) -> trimesh.Trimesh:
        revolved = trimesh.creation.revolve(
            linestring=self.outline()[::-1], sections=self.resolution.sections
        )
        revolved.fix_normals()
        return revolved

    def wedge(self, *, angle: float, start_angle: float) -> trimesh.Trimesh:
        """
        :param angle: The angle the wedge spans about the axis, in radians.
        :param start_angle: The angle about the axis the wedge starts at, in radians.
        :return: The closed wedge of the solid between the two angles.
        """
        outline = self.outline()[1:-1]
        meridian_count = max(2, round(self.resolution.sections * angle / (2 * math.pi)))
        meridian_angles = start_angle + np.linspace(0.0, angle, meridian_count)
        meridians = np.stack(
            [
                np.column_stack(
                    [
                        outline[:, 0] * math.cos(meridian_angle),
                        outline[:, 0] * math.sin(meridian_angle),
                        outline[:, 1],
                    ]
                )
                for meridian_angle in meridian_angles
            ]
        ).reshape(-1, 3)
        top, bottom, centre = (
            len(meridians),
            len(meridians) + 1,
            len(meridians) + 2,
        )
        vertices = np.vstack(
            [
                meridians,
                [[0.0, 0.0, self.half_height], [0.0, 0.0, -self.half_height]],
                [[0.0, 0.0, 0.0]],
            ]
        )
        points = len(outline)
        faces = []
        for meridian in range(meridian_count - 1):
            current, following = meridian * points, (meridian + 1) * points
            faces.append([top, current, following])
            faces.append([bottom, following + points - 1, current + points - 1])
            for point in range(points - 1):
                faces.append([current + point, current + point + 1, following + point])
                faces.append(
                    [current + point + 1, following + point + 1, following + point]
                )
        for side in (0, (meridian_count - 1) * points):
            rim = [top, *range(side, side + points), bottom]
            faces.extend(
                [centre, rim[index], rim[index + 1]] for index in range(len(rim) - 1)
            )
        wedge = trimesh.Trimesh(vertices=vertices, faces=np.array(faces))
        wedge.fix_normals()
        return wedge

    def shrunk(self, *, depth: float) -> RevolvedSolid:
        return replace(
            self, radius=self.radius - depth, half_height=self.half_height - depth
        )

    def spread_poses(self, *, count: int) -> list[TissuePose]:
        """
        :param count: How many poses to spread.
        :return: Poses spread evenly over this solid's surface along a golden-angle
            spiral, from its top to its bottom, ignoring its taper.
        """
        golden_angle = math.pi * (3.0 - math.sqrt(5.0))
        heights = np.linspace(1.0, -1.0, count + 2)[1:-1]
        return [
            TissuePose.around_axis(
                distance=self.radius * math.sqrt(1.0 - height**2),
                angle=golden_angle * number,
                height=self.half_height * height,
            )
            for number, height in enumerate(heights)
        ]


@dataclass(kw_only=True)
class Stalk(TissueSolid):
    """
    A thin cylinder rising from its origin and leaning a little, as the stem of a fruit.
    """

    length: float
    """
    The length of the stalk, in metres.
    """

    radius: float
    """
    The radius of the stalk, in metres.
    """

    lean: float = 0.25
    """
    The angle the stalk leans away from the vertical, in radians.
    """

    def to_trimesh(self) -> trimesh.Trimesh:
        cylinder = trimesh.creation.cylinder(
            radius=self.radius, height=self.length, sections=self.resolution.sections
        )
        cylinder.apply_translation([0.0, 0.0, self.length / 2])
        cylinder.apply_transform(
            trimesh.transformations.rotation_matrix(
                angle=self.lean, direction=[1.0, 0.0, 0.0]
            )
        )
        return cylinder

    def shrunk(self, *, depth: float) -> Stalk:
        return replace(self, radius=self.radius - depth, length=self.length - 2 * depth)


@dataclass(kw_only=True)
class BentTube(TissueSolid):
    """
    A tube that thins to a point at both ends and bends in the x-z plane of its frame,
    its middle at the origin and its ends raised along z, as a banana lying on its back.
    """

    length: float
    """
    The length of the tube along its centre line, in metres.
    """

    radius: float
    """
    The radius of the tube at its middle, in metres.
    """

    bend_radius: float
    """
    The radius of the arc the centre line follows, in metres.
    """

    end_sharpness: float = 0.4
    """
    The exponent of the sine the radius follows from end to end: lower values keep the
    tube thick closer to its ends.
    """

    def to_trimesh(self) -> trimesh.Trimesh:
        rings, sections = self.resolution.rings, self.resolution.sections
        along = np.linspace(0.0, 1.0, rings)
        bend_angles = (along - 0.5) * self.length / self.bend_radius
        centres = np.column_stack(
            [
                self.bend_radius * np.sin(bend_angles),
                np.zeros(rings),
                self.bend_radius * (1.0 - np.cos(bend_angles)),
            ]
        )
        outward = np.column_stack(
            [-np.sin(bend_angles), np.zeros(rings), np.cos(bend_angles)]
        )
        sideways = np.array([0.0, 1.0, 0.0])
        radii = self.radius * np.sin(math.pi * along) ** self.end_sharpness
        around = np.linspace(0.0, 2.0 * math.pi, sections, endpoint=False)
        ring_vertices = (
            centres[1:-1, None, :]
            + radii[1:-1, None, None]
            * (
                np.cos(around)[None, :, None] * outward[1:-1, None, :]
                + np.sin(around)[None, :, None] * sideways[None, None, :]
            )
        ).reshape(-1, 3)
        tube = trimesh.Trimesh(
            vertices=np.vstack([centres[:1], ring_vertices, centres[-1:]]),
            faces=self._faces(),
        )
        tube.fix_normals()
        return tube

    def _faces(self) -> np.ndarray:
        """
        :return: The triangles joining the first tip, the inner rings and the last tip.
        """
        sections = self.resolution.sections
        inner_rings = self.resolution.rings - 2
        last_tip = 1 + inner_rings * sections
        faces = []
        for section in range(sections):
            following = (section + 1) % sections
            faces.append([0, 1 + following, 1 + section])
            for ring in range(inner_rings - 1):
                current = 1 + ring * sections
                upper = current + sections
                faces.append([current + section, current + following, upper + section])
                faces.append([current + following, upper + following, upper + section])
            last_ring = 1 + (inner_rings - 1) * sections
            faces.append([last_ring + section, last_ring + following, last_tip])
        return np.array(faces)

    def shrunk(self, *, depth: float) -> BentTube:
        return replace(self, radius=self.radius - depth, length=self.length - 2 * depth)
