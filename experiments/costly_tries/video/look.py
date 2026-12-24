"""
How the recorded runs of costly tries look: the same scene as in the simulation, with
the arm's real shapes, a cup with a drink and a piece of furniture around the drawer.

Everything added here is only seen. The states drawn are the recorded ones.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import mujoco
import numpy as np
from cases import Source, Task
from experiment_videos.recording import RunRecording

from costly_tries.video.replay import RecordedRun

# %% shapes of the arm


class ArmPaint(StrEnum):
    """
    The materials of the arm in MuJoCo Menagerie.
    """

    BLACK = "black"
    JOINT_GREY = "jointgray"
    BLUE = "urblue"
    LINK_GREY = "linkgray"

    @property
    def color(self) -> tuple[float, float, float, float]:
        """
        :return: Its red, green, blue and opacity.
        """
        return {
            ArmPaint.BLACK: (0.09, 0.09, 0.1, 1.0),
            ArmPaint.JOINT_GREY: (0.32, 0.33, 0.35, 1.0),
            ArmPaint.BLUE: (0.42, 0.66, 0.84, 1.0),
            ArmPaint.LINK_GREY: (0.86, 0.87, 0.88, 1.0),
        }[self]


@dataclass(kw_only=True, frozen=True)
class ArmShapes:
    """
    The meshes MuJoCo Menagerie gives the UR10e, by the body they belong to.
    """

    folder: Path
    """
    The folder ``universal_robots_ur10e`` of MuJoCo Menagerie.
    """

    def add_to(self, *, scene: mujoco.MjSpec) -> None:
        """
        Hides the simple shapes the simulation used and adds the meshes, which touch
        nothing.

        :param scene: The scene.
        """
        arm = mujoco.MjSpec.from_file(str(self.folder / "ur10e.xml"))
        for body in arm.bodies:
            if body.name in ("", "world"):
                continue
            shown = scene.body(body.name)
            for geom in shown.geoms:
                geom.group = 3
            for geom in body.geoms:
                if not geom.meshname:
                    continue
                if scene.mesh(geom.meshname) is None:
                    scene.add_mesh(
                        name=geom.meshname,
                        file=str(self.folder / "assets" / f"{geom.meshname}.obj"),
                    )
                shown.add_geom(
                    type=mujoco.mjtGeom.mjGEOM_MESH,
                    meshname=geom.meshname,
                    rgba=ArmPaint(geom.material).color,
                    contype=0,
                    conaffinity=0,
                    group=2,
                )


# %% things in the scene


@dataclass(kw_only=True, frozen=True)
class Tube:
    """
    An upright cup without a lid, as a mesh.
    """

    radius: float
    """
    The outer radius in metres.
    """

    bottom: float
    """
    The height of the foot in metres.
    """

    top: float
    """
    The height of the rim in metres.
    """

    wall: float = 0.0022
    """
    The thickness of the wall in metres.
    """

    corners: int = 48
    """
    How many corners approximate the circle.
    """

    def add_to(self, *, scene: mujoco.MjSpec, name: str) -> None:
        """
        :param scene: The scene that gets the mesh.
        :param name: The name of the mesh.
        """
        inner = self.radius - self.wall
        profile = [
            (0.0, self.bottom),
            (self.radius - 0.003, self.bottom),
            (self.radius, self.bottom + 0.003),
            (self.radius, self.top),
            (inner, self.top),
            (inner, self.bottom + self.wall),
            (0.0, self.bottom + self.wall),
        ]
        angles = np.linspace(0, 2 * np.pi, self.corners, endpoint=False)
        points = [
            (radius * np.cos(angle), radius * np.sin(angle), height)
            for radius, height in profile
            for angle in angles
        ]
        faces = []
        for ring in range(len(profile) - 1):
            for corner in range(self.corners):
                after = (corner + 1) % self.corners
                low, low_after = ring * self.corners + np.array([corner, after])
                high, high_after = low + self.corners, low_after + self.corners
                faces += [(low, low_after, high_after), (low, high_after, high)]
        scene.add_mesh(
            name=name,
            uservert=np.array(points).ravel(),
            userface=np.array(faces).ravel(),
            inertia=mujoco.mjtMeshInertia.mjMESH_INERTIA_SHELL,
        )


@dataclass(kw_only=True)
class SceneLook:
    """
    The scene of one run as it is drawn.
    """

    run: RecordedRun
    """
    The simulated run, for what is wrong in it.
    """

    arm_shapes: ArmShapes
    """
    The shapes of the arm.
    """

    width: int = 584
    """
    The width of a picture in pixels.
    """

    height: int = 384
    """
    The height of a picture in pixels.
    """

    model: mujoco.MjModel = field(init=False)
    """
    The scene that is drawn, with the same joints as the simulated one.
    """

    data: mujoco.MjData = field(init=False)
    """
    Its state.
    """

    renderer: mujoco.Renderer = field(init=False)
    """
    What draws it.
    """

    @property
    def task(self) -> Task:
        """
        :return: The task of the run.
        """
        return self.run.case.task

    def __post_init__(self) -> None:
        scene = mujoco.MjSpec.from_file(str(self.run.scene))
        self.arm_shapes.add_to(scene=scene)
        self.light_scene(scene=scene)
        if self.task is Task.CUP:
            self.furnish_worktop(scene=scene)
        else:
            self.furnish_drawer(scene=scene)
        scene.visual.global_.offwidth = max(self.width, 1600)
        scene.visual.global_.offheight = max(self.height, 1000)
        scene.visual.quality.shadowsize = 8192
        scene.visual.quality.offsamples = 8
        self.model = scene.compile()
        self.copy_case()
        self.data = mujoco.MjData(self.model)
        self.renderer = mujoco.Renderer(self.model, self.height, self.width)

    def copy_case(self) -> None:
        """
        Takes over what is wrong in the case where it can be seen: the bent hand and the
        thing on the tray.
        """
        self.model.body_pos[:] = self.run.model.body_pos
        if self.task is Task.CUP:
            simulated, drawn = self.run.model.geom("lid"), self.model.geom("lid")
            drawn.pos[:], drawn.size[:] = simulated.pos, simulated.size
            if Source.PLACE_NOT_FLAT not in self.run.case.sources:
                drawn.group[:] = 3

    # %% furnishing

    def light_scene(self, *, scene: mujoco.MjSpec) -> None:
        """
        :param scene: The scene that gets soft light, a plain wall colour and a floor.
        """
        scene.visual.headlight.ambient = [0.42, 0.42, 0.42]
        scene.visual.headlight.diffuse = [0.28, 0.28, 0.28]
        scene.visual.headlight.specular = [0.1, 0.1, 0.1]
        direction, floor = [0.35, 0.35, -1.3], [0.86, 0.88, 0.90, 1]
        if self.task is Task.DRAWER:
            direction, floor = [0.75, 0.35, -1.1], [0.925, 0.945, 0.965, 1]
        for light in scene.lights:
            light.type = mujoco.mjtLightType.mjLIGHT_DIRECTIONAL
            light.pos = [0.0, -1.2, 2.6]
            light.dir = direction
            light.diffuse = [0.52, 0.51, 0.50]
            light.specular = [0.2, 0.2, 0.2]
        scene.texture("sky").rgb1 = [0.875, 0.89, 0.902]
        scene.texture("sky").rgb2 = [0.875, 0.89, 0.902]
        scene.geom("floor").rgba = floor
        scene.geom("floor").size = [1.45, 1.45, 0.1]
        scene.visual.map.shadowclip = 2.0

    @staticmethod
    def add_block(
        *,
        body: mujoco.MjsBody,
        center: tuple[float, float, float],
        half_size: tuple[float, float, float],
        color: tuple[float, float, float],
    ) -> None:
        """
        Adds a block that is only seen.

        :param body: What it is part of.
        :param center: Its middle in the body's frame, in metres.
        :param half_size: Half its size, in metres.
        :param color: Its colour.
        """
        body.add_geom(
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=center,
            size=half_size,
            rgba=(*color, 1.0),
            contype=0,
            conaffinity=0,
        )

    def furnish_worktop(self, *, scene: mujoco.MjSpec) -> None:
        """
        :param scene: The cup scene, which gets a cup with a drink, a tray with a rim and a
            table with legs.
        """
        cup = scene.body("cup")
        for geom in cup.geoms:
            geom.group = 3
        Tube(radius=0.034, bottom=0.0, top=0.12).add_to(scene=scene, name="cup_shape")
        cup.add_geom(
            name="cup_shape",
            type=mujoco.mjtGeom.mjGEOM_MESH,
            meshname="cup_shape",
            rgba=[0.93, 0.42, 0.20, 1.0],
            contype=0,
            conaffinity=0,
        )
        cup.add_geom(
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            pos=[0, 0, 0.103],
            size=[0.0315, 0.001, 0],
            rgba=[0.28, 0.15, 0.08, 1.0],
            contype=0,
            conaffinity=0,
        )
        scene.geom("worktop").rgba = [0.80, 0.68, 0.52, 1]
        scene.geom("tray_plate").rgba = [0.25, 0.42, 0.56, 1]
        scene.geom("lid").rgba = [0.95, 0.80, 0.25, 1]
        tray = scene.body("tray")
        rim = (0.20, 0.35, 0.48)
        for side in (-1, 1):
            self.add_block(
                body=tray,
                center=(side * 0.092, 0, 0.008),
                half_size=(0.003, 0.165, 0.008),
                color=rim,
            )
            self.add_block(
                body=tray,
                center=(0, side * 0.162, 0.008),
                half_size=(0.095, 0.003, 0.008),
                color=rim,
            )
        for x in (0.42, 0.82):
            for y in (-0.46, 0.56):
                self.add_block(
                    body=scene.worldbody,
                    center=(x, y, -0.395),
                    half_size=(0.02, 0.02, 0.355),
                    color=(0.55, 0.45, 0.34),
                )
        self.add_block(
            body=scene.worldbody,
            center=(0, 0, -0.38),
            half_size=(0.11, 0.11, 0.37),
            color=(0.45, 0.48, 0.52),
        )

    def furnish_drawer(self, *, scene: mujoco.MjSpec) -> None:
        """
        :param scene: The drawer scene, which gets a chest around the drawer.
        """
        wood, front = (0.93, 0.92, 0.89), (0.80, 0.62, 0.42)
        cabinet = scene.body("cabinet")
        for geom in cabinet.geoms:
            geom.rgba = [*wood, 1]
            geom.pos[0] += 0.012
        self.add_block(
            body=cabinet,
            center=(0.252, 0, -0.40),
            half_size=(0.23, 0.26, 0.25),
            color=wood,
        )
        self.add_block(
            body=cabinet,
            center=(0.225, 0, 0.165),
            half_size=(0.26, 0.29, 0.015),
            color=(0.62, 0.45, 0.30),
        )
        self.add_block(
            body=cabinet,
            center=(0.475, 0, 0),
            half_size=(0.005, 0.26, 0.15),
            color=wood,
        )
        for height in (-0.27, -0.50):
            self.add_block(
                body=cabinet,
                center=(0.0, 0, height),
                half_size=(0.01, 0.235, 0.1),
                color=front,
            )
            self.add_block(
                body=cabinet,
                center=(-0.045, 0, height),
                half_size=(0.007, 0.06, 0.007),
                color=(0.55, 0.57, 0.60),
            )
            for side in (-1, 1):
                self.add_block(
                    body=cabinet,
                    center=(-0.025, side * 0.055, height),
                    half_size=(0.02, 0.005, 0.005),
                    color=(0.55, 0.57, 0.60),
                )
        scene.geom("front").rgba = [*front, 1]
        scene.geom("handle").rgba = [0.35, 0.37, 0.40, 1]
        drawer = scene.body("drawer")
        for side in (-1, 1):
            self.add_block(
                body=drawer,
                center=(0.2, side * 0.215, -0.03),
                half_size=(0.19, 0.006, 0.06),
                color=(0.88, 0.74, 0.55),
            )
        scene.geom("stool").rgba = [0.45, 0.30, 0.22, 1]
        if Source.STOOL_IN_THE_WAY not in self.run.case.sources:
            scene.geom("stool").group = 3
        self.add_block(
            body=scene.worldbody,
            center=(0, 0, -0.15),
            half_size=(0.11, 0.11, 0.15),
            color=(0.45, 0.48, 0.52),
        )

    # %% drawing

    @property
    def viewpoint(self) -> mujoco.MjvCamera:
        """
        :return: From where the task is best seen.
        """
        camera = mujoco.MjvCamera()
        if self.task is Task.CUP:
            camera.lookat[:] = [0.60, 0.07, 0.10]
            camera.distance, camera.azimuth, camera.elevation = 0.98, 160, -24
        else:
            camera.lookat[:] = [0.80, 0.06, 0.32]
            camera.distance, camera.azimuth, camera.elevation = 1.2, 50, -24
        return camera

    def draw(
        self, *, positions: list[float], viewpoint: mujoco.MjvCamera | None = None
    ) -> np.ndarray:
        """
        :param positions: The recorded joint positions.
        :param viewpoint: From where to look, None for :attr:`viewpoint`.
        :return: The picture.
        """
        self.data.qpos[:] = positions
        mujoco.mj_kinematics(self.model, self.data)
        mujoco.mj_comPos(self.model, self.data)
        mujoco.mj_camlight(self.model, self.data)
        options = mujoco.MjvOption()
        options.geomgroup[3] = 0
        options.sitegroup[:] = 0
        self.renderer.update_scene(
            self.data, viewpoint or self.viewpoint, scene_option=options
        )
        return self.renderer.render().copy()

    def draw_at(self, *, recording: RunRecording, second: float) -> np.ndarray:
        """
        :param recording: A recording of this run.
        :param second: A time of the run.
        :return: The picture at that time.
        """
        return self.draw(
            positions=recording.positions[recording.index_at(second=second)]
        )
