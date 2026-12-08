"""
The apartment's kitchen with fruits of every kind the semantic digital twin knows lying
on its dining table, each with its anatomy: peel, flesh, core, seeds, pit and the rest.
"""

from __future__ import annotations

# %% Imports

import math
from dataclasses import dataclass, field
from enum import StrEnum

from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from experiments.fruit_anatomy.fruit_models import (
    AppleModel,
    AvocadoModel,
    BananaModel,
    CucumberModel,
    FruitModel,
    OrangeModel,
    PeachModel,
    StrawberryModel,
    TissueColor,
    TomatoModel,
    WatermelonModel,
)
from semantic_digital_twin.reasoning.world_reasoner import WorldReasoner
from semantic_digital_twin.semantic_annotations.qualities.quality import (
    RipenessStage,
)
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    DiningTable,
    Fruit,
    Table,
)
from semantic_digital_twin.specifications.worlds import WorldSpecification
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.geometry import VolumetricBoundingBox
from semantic_digital_twin.world_source import WorldSource

# %% The apartment


class ApartmentFile(StrEnum):
    """
    The files the apartment is built from, as ``package://`` URIs.
    """

    APARTMENT = "package://iai_garmi_apartment/mjcf/scene-bodies.xml"
    """
    The apartment's MuJoCo scene.
    """


class ApartmentBody(StrEnum):
    """
    The bodies of the apartment the fruits are placed by.
    """

    KITCHEN_TABLE = "dining_table_0"
    """
    The dining table next to the kitchen counter.
    """


# %% Placements


@dataclass(kw_only=True)
class TablePlacement:
    """
    Where a fruit lies on the table: as fractions of the table top's half extents from
    its centre, so the arrangement follows the table's size.
    """

    model: FruitModel
    """
    The fruit.
    """

    along_length: float
    """
    From -1 at one end of the table's longer side to 1 at the other.
    """

    along_width: float
    """
    From -1 at one edge of the table's shorter side to 1 at the other.
    """

    heading: float = 0.0
    """
    The fruit's turn about the vertical, in radians.
    """

    def table_T_fruit(
        self, *, top: VolumetricBoundingBox
    ) -> HomogeneousTransformationMatrix3Dimensional:
        """
        :param top: The table's bounding box in its own frame.
        :return: The pose of the fruit resting on the table top, in the table's frame.
        """
        length_axis_is_x = top.depth >= top.width
        along_x, along_y = (
            (self.along_length, self.along_width)
            if length_axis_is_x
            else (self.along_width, self.along_length)
        )
        return HomogeneousTransformationMatrix3Dimensional.from_xyz_rpy(
            x=float(top.center.x) + along_x * top.depth / 2,
            y=float(top.center.y) + along_y * top.width / 2,
            z=top.max_z + self.model.resting_height(),
            yaw=self.heading,
        )


# %% The environment


@dataclass(kw_only=True)
class FruitsOnKitchenTable(WorldSource):
    """
    The apartment with its furniture annotated, and fruits lying on its kitchen table.
    """

    placements: list[TablePlacement] = field(
        default_factory=lambda: FruitsOnKitchenTable.every_kind_of_fruit()
    )
    """
    The fruits and where each lies on the table.
    """

    @staticmethod
    def every_kind_of_fruit() -> list[TablePlacement]:
        """
        :return: One fruit of every kind the semantic digital twin models, and a second,
            green and overripe apple, arranged around a watermelon in the table's
            middle.
        """
        return [
            TablePlacement(
                model=WatermelonModel(
                    name="watermelon", ripeness_stage=RipenessStage.RIPE
                ),
                along_length=0.0,
                along_width=0.0,
            ),
            TablePlacement(
                model=AppleModel(name="red_apple", ripeness_stage=RipenessStage.RIPE),
                along_length=-0.5,
                along_width=-0.45,
            ),
            TablePlacement(
                model=AppleModel(
                    name="green_apple",
                    ripeness_stage=RipenessStage.OVERRIPE,
                    peel_color=TissueColor.GREEN_APPLE_PEEL,
                ),
                along_length=-0.3,
                along_width=-0.6,
            ),
            TablePlacement(
                model=OrangeModel(name="orange", ripeness_stage=RipenessStage.RIPE),
                along_length=-0.55,
                along_width=0.1,
            ),
            TablePlacement(
                model=AvocadoModel(name="avocado", ripeness_stage=RipenessStage.UNRIPE),
                along_length=-0.5,
                along_width=0.55,
                heading=math.pi / 5,
            ),
            TablePlacement(
                model=BananaModel(name="banana", ripeness_stage=RipenessStage.RIPE),
                along_length=0.45,
                along_width=-0.5,
                heading=math.pi / 2,
            ),
            TablePlacement(
                model=PeachModel(name="peach", ripeness_stage=RipenessStage.OVERRIPE),
                along_length=0.3,
                along_width=0.5,
            ),
            TablePlacement(
                model=StrawberryModel(
                    name="strawberry", ripeness_stage=RipenessStage.RIPE
                ),
                along_length=0.5,
                along_width=0.15,
            ),
            TablePlacement(
                model=TomatoModel(name="tomato", ripeness_stage=RipenessStage.RIPE),
                along_length=0.62,
                along_width=0.55,
            ),
            TablePlacement(
                model=CucumberModel(
                    name="cucumber", ripeness_stage=RipenessStage.UNRIPE
                ),
                along_length=0.05,
                along_width=0.62,
            ),
        ]

    def create_world(self) -> World:
        world = WorldSpecification.from_mjcf(
            file_path=ApartmentFile.APARTMENT, use_visual_as_collision_backup=True
        ).create_world()
        inferred = WorldReasoner(world=world).infer_semantic_annotations()
        table = DiningTable(
            root=world.get_body_by_name(name=ApartmentBody.KITCHEN_TABLE)
        )
        with world.modify_world():
            world.add_semantic_annotations(semantic_annotations=[*inferred, table])
        self.lay_fruits_on(world=world, table=table)
        return world

    def lay_fruits_on(self, *, world: World, table: Table) -> list[Fruit]:
        """
        Spawn every fruit of :attr:`placements` resting on ``table``'s top, free to
        move relative to it.

        :param world: The world holding ``table``.
        :param table: The table to lay the fruits on.
        :return: The spawned fruits, in the order of :attr:`placements`.
        """
        top = table.root.collision.bounding_box_collection_in_frame(
            reference_frame=table.root
        ).bounding_box()
        return [
            placement.model.spawn(
                world=world,
                parent=table.root,
                parent_T_fruit=placement.table_T_fruit(top=top),
            )
            for placement in self.placements
        ]
