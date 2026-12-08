"""
Models of whole fruits that spawn a fruit together with each of its anatomical parts, so
the peel, the flesh, the seeds, the pit and the rest of a fruit are bodies of their own,
each annotated as the part it is and nested inside the fruit the way it grows.

.. note:: The sizes and colours are typical of each fruit and chosen for display; the
    thickness of a peel is the one its class records where it records one.
"""

from __future__ import annotations

# %% Imports

import math
from abc import ABC, abstractmethod
from dataclasses import MISSING, dataclass
from enum import StrEnum

import trimesh
from typing_extensions import Generic, TypeVar

from experiments.fruit_anatomy.tissue_geometry import (
    BentTube,
    RevolvedSolid,
    Stalk,
    TissuePose,
    TissueSolid,
)
from krrood.class_diagrams.class_diagram import WrappedClass
from krrood.patterns.classproperty import classproperty
from krrood.patterns.subclass_safe_generic import SubClassSafeGeneric
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.semantic_annotations.qualities.quality import (
    PhysicalThickness,
    Ripeness,
    RipenessStage,
)
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Apple,
    AppleFlesh,
    ApplePeel,
    Avocado,
    AvocadoFlesh,
    AvocadoPeel,
    Banana,
    BananaFlesh,
    BananaPeel,
    CitrusSegment,
    Core,
    Cucumber,
    CucumberFlesh,
    Flesh,
    Fruit,
    FruitPart,
    Orange,
    OrangePeel,
    Peach,
    PeachPeel,
    Peel,
    Pit,
    Seed,
    SeedChamber,
    Stem,
    Strawberry,
    StrawberryFlesh,
    StrawberryPith,
    Tomato,
    TomatoFlesh,
    TomatoPeel,
    TomatoSeedChamber,
    Watermelon,
    WatermelonFlesh,
    WatermelonPeel,
)
from semantic_digital_twin.specifications.connections import (
    Connection6DoFSpecification,
)
from semantic_digital_twin.specifications.kinematic_structure_entities import (
    BodySpecification,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.geometry import (
    Color,
    Mesh,
    MeshFileFormat,
)
from semantic_digital_twin.world_description.shape_collection import ShapeCollection
from semantic_digital_twin.world_description.world_entity import (
    KinematicStructureEntity,
)

GenericFruit = TypeVar("GenericFruit", bound=Fruit)
"""
The type of fruit a model spawns.
"""

# %% Colours


class TissueColor(StrEnum):
    """
    The colour each tissue is drawn in, as a hexadecimal RGB value.
    """

    RED_APPLE_PEEL = "#b3122e"
    """
    The skin of a red apple.
    """

    GREEN_APPLE_PEEL = "#8dbb2f"
    """
    The skin of a green apple.
    """

    APPLE_FLESH = "#f3e7b5"
    """
    The cream-coloured flesh of an apple.
    """

    APPLE_CORE = "#d9c27f"
    """
    The tougher, yellower core of an apple.
    """

    SEED = "#3f2412"
    """
    A dark brown seed.
    """

    STEM = "#5b3a1e"
    """
    A woody stalk.
    """

    ORANGE_PEEL = "#f28c1b"
    """
    The rind of an orange.
    """

    ORANGE_SEGMENT = "#ffb347"
    """
    The juicy segments of an orange.
    """

    AVOCADO_PEEL = "#2f3d1c"
    """
    The dark, pebbly skin of a Hass avocado.
    """

    AVOCADO_FLESH = "#d8e08a"
    """
    The pale green flesh of an avocado.
    """

    PIT = "#7a4a2a"
    """
    The brown stone of an avocado or a peach.
    """

    BANANA_PEEL = "#f5d33f"
    """
    The skin of a ripe banana.
    """

    BANANA_FLESH = "#f8efc8"
    """
    The flesh of a banana.
    """

    PEACH_PEEL = "#f6a04d"
    """
    The skin of a peach.
    """

    PEACH_FLESH = "#fbc36b"
    """
    The flesh of a peach.
    """

    STRAWBERRY_PEEL = "#d7263d"
    """
    The red surface of a strawberry.
    """

    STRAWBERRY_FLESH = "#f2707f"
    """
    The flesh of a strawberry.
    """

    STRAWBERRY_PITH = "#fbe3e6"
    """
    The pale centre of a strawberry.
    """

    TOMATO_PEEL = "#e0301e"
    """
    The skin of a red tomato.
    """

    TOMATO_FLESH = "#f25c45"
    """
    The flesh of a tomato.
    """

    TOMATO_SEED_CHAMBER = "#c9d65c"
    """
    The green-yellow gel around the seeds of a tomato.
    """

    CUCUMBER_PEEL = "#2e5e1f"
    """
    The dark green skin of a cucumber.
    """

    CUCUMBER_FLESH = "#cfe6a3"
    """
    The pale flesh of a cucumber.
    """

    CUCUMBER_SEED_CHAMBER = "#eef4d2"
    """
    The soft centre of a cucumber.
    """

    WATERMELON_PEEL = "#2b6e2f"
    """
    The green rind of a watermelon.
    """

    WATERMELON_FLESH = "#ef3e4a"
    """
    The red flesh of a watermelon.
    """

    def to_color(self) -> Color:
        """
        :return: The colour as the semantic digital twin stores it.
        """
        return Color.from_hex(hex_color=self.value)


# %% Peel thickness


@dataclass(kw_only=True)
class PeelThickness:
    """
    How thick the peel of a fruit model is drawn: as its class records it where it
    records a thickness, the centre of the measured range.
    """

    peel_type: type[Peel]
    """
    The class of the peel.
    """

    unmeasured_thickness: float
    """
    The thickness, in metres, drawn for a peel whose class records none.
    """

    def metres(self) -> float:
        """
        :return: The drawn thickness, in metres.
        """
        measured = [
            wrapped_field.field.default_factory()
            for wrapped_field in WrappedClass(clazz=self.peel_type).fields
            if wrapped_field.type_endpoint is PhysicalThickness
            and wrapped_field.field.default_factory is not MISSING
        ]
        if not measured:
            return self.unmeasured_thickness
        [thickness] = measured
        return thickness.value.center()


# %% Tissues


@dataclass(kw_only=True)
class FruitTissue:
    """
    One tissue of a fruit model: the part it becomes, the shape it takes in the frame of
    its fruit and the colour it is drawn in.
    """

    part_type: type[FruitPart]
    """
    The class of the part the tissue becomes.
    """

    name: str
    """
    The tissue's name within its fruit, such as ``peel`` or ``seed_3``.
    """

    mesh: trimesh.Trimesh
    """
    The tissue's closed surface in the frame of its fruit.
    """

    color: TissueColor
    """
    The colour the tissue is drawn in.
    """

    def spawn(self, *, world: World, fruit: Fruit) -> FruitPart:
        """
        Add the tissue to ``world`` as a part of ``fruit``, fixed to it.

        Must be called inside ``world``'s modification context.

        :param world: The world holding ``fruit``.
        :param fruit: The fruit the tissue belongs to.
        :return: The part the tissue became.
        """
        shape = Mesh.from_trimesh(mesh=self.mesh, file_type=MeshFileFormat.OBJ)
        shape.color = self.color.to_color()
        part_name = f"{fruit.root.name.name}_{self.name}"
        part = self.part_type.get_annotation_specification(
            name=part_name,
            root_specification=BodySpecification(
                name=part_name, shapes=ShapeCollection(shapes=[shape])
            ),
        ).spawn(world=world, parent=fruit.root)
        fruit.add(part=part)
        return part


# %% Fruit models


@dataclass(kw_only=True)
class FruitModel(Generic[GenericFruit], SubClassSafeGeneric, ABC):
    """
    A whole fruit of one kind with every part its anatomy has, ready to be spawned.
    """

    name: str
    """
    The name of the fruit's body and annotation, and the prefix of its parts' names.
    """

    ripeness_stage: RipenessStage
    """
    How ripe the fruit is.
    """

    @classproperty
    def fruit_type(cls) -> type[GenericFruit]:
        """
        :return: The class of the fruit the model spawns.
        """
        return cls.get_type_of_generic_parameter(parameter=GenericFruit)

    @abstractmethod
    def outer_solid(self) -> TissueSolid:
        """
        :return: The solid the whole fruit fills, in the fruit's frame.
        """

    @abstractmethod
    def tissues(self) -> list[FruitTissue]:
        """
        :return: Every tissue of the fruit, from the outside in.
        """

    def resting_height(self) -> float:
        """
        :return: How far above a surface the fruit's origin lies when the fruit rests
            on it, in metres: the depth of the lowest point of its outermost tissue.
        """
        [outermost, *_] = self.tissues()
        return -float(outermost.mesh.bounds[0][2])

    def spawn(
        self,
        *,
        world: World,
        parent: KinematicStructureEntity,
        parent_T_fruit: HomogeneousTransformationMatrix3Dimensional,
    ) -> GenericFruit:
        """
        Spawn the fruit, free to move relative to ``parent``, with every one of its
        tissues as a part fixed to it.

        :param world: The world to spawn the fruit in.
        :param parent: What the fruit lies on.
        :param parent_T_fruit: The fruit's pose relative to ``parent``.
        :return: The spawned fruit.
        """
        with world.modify_world():
            fruit = self.fruit_type.get_annotation_specification(
                name=self.name,
                root_specification=BodySpecification(name=self.name),
                parent_connection_specification=Connection6DoFSpecification(),
            ).spawn(world=world, parent=parent, parent_T_self=parent_T_fruit)
            fruit.set_quality(quality=Ripeness.from_stage(stage=self.ripeness_stage))
            for tissue in self.tissues():
                tissue.spawn(world=world, fruit=fruit)
        return fruit


@dataclass(kw_only=True)
class AppleModel(FruitModel[Apple]):
    """
    An apple: its peel, its flesh, the core at its centre, five seeds around the axis of
    the core, and its stem.
    """

    peel_color: TissueColor = TissueColor.RED_APPLE_PEEL
    """
    The colour of the peel, which depends on the variety.
    """

    seed_count: int = 5
    """
    How many seeds the core holds, one in each of its five chambers.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.04, half_height=0.036, taper=0.12)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=ApplePeel, unmeasured_thickness=0.0005
        ).metres()
        seed = RevolvedSolid(radius=0.0028, half_height=0.0045, taper=-0.5)
        return [
            FruitTissue(
                part_type=ApplePeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=self.peel_color,
            ),
            FruitTissue(
                part_type=AppleFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.APPLE_FLESH,
            ),
            FruitTissue(
                part_type=Core,
                name="core",
                mesh=RevolvedSolid(radius=0.013, half_height=0.024).to_trimesh(),
                color=TissueColor.APPLE_CORE,
            ),
            *[
                FruitTissue(
                    part_type=Seed,
                    name=f"seed_{number + 1}",
                    mesh=seed.posed(
                        pose=TissuePose.around_axis(
                            distance=0.0075,
                            angle=2 * math.pi * number / self.seed_count,
                            height=0.002,
                        )
                    ),
                    color=TissueColor.SEED,
                )
                for number in range(self.seed_count)
            ],
            FruitTissue(
                part_type=Stem,
                name="stem",
                mesh=Stalk(length=0.022, radius=0.0018).posed(
                    pose=TissuePose(position=(0.0, 0.0, outer.half_height - 0.004))
                ),
                color=TissueColor.STEM,
            ),
        ]


@dataclass(kw_only=True)
class OrangeModel(FruitModel[Orange]):
    """
    An orange: its thick peel around a ring of segments.
    """

    segment_count: int = 10
    """
    How many segments the flesh is divided into.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.04, half_height=0.038)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=OrangePeel, unmeasured_thickness=0.005
        ).metres()
        inside = outer.shrunk(depth=peel_thickness)
        segment_angle = 2 * math.pi / self.segment_count
        return [
            FruitTissue(
                part_type=OrangePeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.ORANGE_PEEL,
            ),
            *[
                FruitTissue(
                    part_type=CitrusSegment,
                    name=f"segment_{number + 1}",
                    mesh=inside.wedge(
                        angle=segment_angle * 0.94, start_angle=segment_angle * number
                    ),
                    color=TissueColor.ORANGE_SEGMENT,
                )
                for number in range(self.segment_count)
            ],
        ]


@dataclass(kw_only=True)
class AvocadoModel(FruitModel[Avocado]):
    """
    An avocado: its dark peel, its pale flesh and the large pit in its wider half.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.036, half_height=0.052, taper=-0.3)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=AvocadoPeel, unmeasured_thickness=0.0016
        ).metres()
        return [
            FruitTissue(
                part_type=AvocadoPeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.AVOCADO_PEEL,
            ),
            FruitTissue(
                part_type=AvocadoFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.AVOCADO_FLESH,
            ),
            FruitTissue(
                part_type=Pit,
                name="pit",
                mesh=RevolvedSolid(radius=0.02, half_height=0.024, taper=-0.1).posed(
                    pose=TissuePose(position=(0.0, 0.0, -0.012))
                ),
                color=TissueColor.PIT,
            ),
        ]


@dataclass(kw_only=True)
class BananaModel(FruitModel[Banana]):
    """
    A banana lying on its back: its peel around its flesh.
    """

    def outer_solid(self) -> BentTube:
        return BentTube(length=0.19, radius=0.018, bend_radius=0.16)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=BananaPeel, unmeasured_thickness=0.003
        ).metres()
        return [
            FruitTissue(
                part_type=BananaPeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.BANANA_PEEL,
            ),
            FruitTissue(
                part_type=BananaFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.BANANA_FLESH,
            ),
        ]


@dataclass(kw_only=True)
class PeachModel(FruitModel[Peach]):
    """
    A peach: its peel, its flesh, the stone at its centre and its stem.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.035, half_height=0.034, taper=0.05)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=PeachPeel, unmeasured_thickness=0.0004
        ).metres()
        return [
            FruitTissue(
                part_type=PeachPeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.PEACH_PEEL,
            ),
            FruitTissue(
                part_type=Flesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.PEACH_FLESH,
            ),
            FruitTissue(
                part_type=Pit,
                name="pit",
                mesh=RevolvedSolid(
                    radius=0.012, half_height=0.016, taper=0.2
                ).to_trimesh(),
                color=TissueColor.PIT,
            ),
            FruitTissue(
                part_type=Stem,
                name="stem",
                mesh=Stalk(length=0.008, radius=0.0015).posed(
                    pose=TissuePose(position=(0.0, 0.0, outer.half_height - 0.002))
                ),
                color=TissueColor.STEM,
            ),
        ]


@dataclass(kw_only=True)
class StrawberryModel(FruitModel[Strawberry]):
    """
    A strawberry: its red surface, its flesh and the pale pith along its centre.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.016, half_height=0.022, taper=0.45)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=Peel, unmeasured_thickness=0.0005
        ).metres()
        return [
            FruitTissue(
                part_type=Peel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.STRAWBERRY_PEEL,
            ),
            FruitTissue(
                part_type=StrawberryFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.STRAWBERRY_FLESH,
            ),
            FruitTissue(
                part_type=StrawberryPith,
                name="pith",
                mesh=RevolvedSolid(
                    radius=0.005, half_height=0.016, taper=0.3
                ).to_trimesh(),
                color=TissueColor.STRAWBERRY_PITH,
            ),
        ]


@dataclass(kw_only=True)
class TomatoModel(FruitModel[Tomato]):
    """
    A tomato: its peel, its flesh and the gel of its three-chambered centre.
    """

    chamber_count: int = 3
    """
    How many lobes the seed chamber has.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.034, half_height=0.027)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=TomatoPeel, unmeasured_thickness=0.0004
        ).metres()
        lobe = RevolvedSolid(radius=0.011, half_height=0.016)
        return [
            FruitTissue(
                part_type=TomatoPeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.TOMATO_PEEL,
            ),
            FruitTissue(
                part_type=TomatoFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.TOMATO_FLESH,
            ),
            FruitTissue(
                part_type=TomatoSeedChamber,
                name="seed_chamber",
                mesh=trimesh.util.concatenate(
                    [
                        lobe.posed(
                            pose=TissuePose.around_axis(
                                distance=0.011,
                                angle=2 * math.pi * number / self.chamber_count,
                                height=0.0,
                            )
                        )
                        for number in range(self.chamber_count)
                    ]
                ),
                color=TissueColor.TOMATO_SEED_CHAMBER,
            ),
        ]


@dataclass(kw_only=True)
class CucumberModel(FruitModel[Cucumber]):
    """
    A cucumber lying along its length: its peel, its flesh and its soft seed chamber.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.022, half_height=0.1)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=Peel, unmeasured_thickness=0.001
        ).metres()
        lying = TissuePose(axis_along_x=True)
        return [
            FruitTissue(
                part_type=Peel,
                name="peel",
                mesh=lying.apply(mesh=outer.shell(thickness=peel_thickness)),
                color=TissueColor.CUCUMBER_PEEL,
            ),
            FruitTissue(
                part_type=CucumberFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).posed(pose=lying),
                color=TissueColor.CUCUMBER_FLESH,
            ),
            FruitTissue(
                part_type=SeedChamber,
                name="seed_chamber",
                mesh=RevolvedSolid(radius=0.011, half_height=0.085).posed(pose=lying),
                color=TissueColor.CUCUMBER_SEED_CHAMBER,
            ),
        ]


@dataclass(kw_only=True)
class WatermelonModel(FruitModel[Watermelon]):
    """
    A small round watermelon: its thick rind, its red flesh and the seeds spread through
    the flesh.
    """

    seed_count: int = 36
    """
    How many seeds the flesh holds.
    """

    def outer_solid(self) -> RevolvedSolid:
        return RevolvedSolid(radius=0.1, half_height=0.092)

    def tissues(self) -> list[FruitTissue]:
        outer = self.outer_solid()
        peel_thickness = PeelThickness(
            peel_type=WatermelonPeel, unmeasured_thickness=0.015
        ).metres()
        seed = RevolvedSolid(radius=0.0035, half_height=0.006, taper=-0.4)
        return [
            FruitTissue(
                part_type=WatermelonPeel,
                name="peel",
                mesh=outer.shell(thickness=peel_thickness),
                color=TissueColor.WATERMELON_PEEL,
            ),
            FruitTissue(
                part_type=WatermelonFlesh,
                name="flesh",
                mesh=outer.shrunk(depth=peel_thickness).to_trimesh(),
                color=TissueColor.WATERMELON_FLESH,
            ),
            *[
                FruitTissue(
                    part_type=Seed,
                    name=f"seed_{number + 1}",
                    mesh=seed.posed(pose=pose),
                    color=TissueColor.SEED,
                )
                for number, pose in enumerate(
                    RevolvedSolid(
                        radius=0.5 * outer.radius, half_height=0.5 * outer.half_height
                    ).spread_poses(count=self.seed_count)
                )
            ],
        ]
