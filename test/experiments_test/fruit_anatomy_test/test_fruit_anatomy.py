"""
Tests for the fruit anatomy demo: the tissue solids, the fruits spawned with every part
of their anatomy, and fruits laid on a table and asked about in the entity query
language.
"""

from __future__ import annotations

# %% Imports

import importlib.util
import math
from dataclasses import dataclass

import pytest

from experiments.fruit_anatomy.fruit_models import (
    AppleModel,
    FruitModel,
    OrangeModel,
    PeelThickness,
)
from experiments.fruit_anatomy.kitchen_table import FruitsOnKitchenTable
from experiments.fruit_anatomy.tissue_geometry import (
    BentTube,
    RevolvedSolid,
    TissueSolid,
)
from krrood.entity_query_language.factories import a, an, none_is
from krrood_spatial_math.spatial_types import (
    HomogeneousTransformationMatrix3Dimensional,
)
from semantic_digital_twin.semantic_annotations.part_whole.fruit_parts import HasPit
from semantic_digital_twin.semantic_annotations.qualities.quality import (
    RipenessStage,
)
from semantic_digital_twin.semantic_annotations.semantic_annotations import (
    Apple,
    CitrusFruit,
    CitrusSegment,
    DiningTable,
    Fruit,
    OrangePeel,
    Peel,
    Pit,
    Seed,
    SeedChamber,
)
from semantic_digital_twin.world import World
from semantic_digital_twin.world_description.geometry import Scale
from semantic_digital_twin.world_description.world_entity import Body

# %% Fixtures


@pytest.fixture
def table_world() -> tuple[World, DiningTable]:
    """
    An empty world holding only a dining table.
    """
    world = World.create_with_root_body(root_body_name="root")
    table = DiningTable.create_with_new_body_in_world(
        name="table", world=world, scale=Scale(x=1.35, y=0.85, z=0.76)
    )
    return world, table


@dataclass(kw_only=True)
class FruitTable:
    """
    Fruits laid on a dining table, with the arrangement they were laid out by.
    """

    environment: FruitsOnKitchenTable
    """
    The arrangement.
    """

    fruits: list[Fruit]
    """
    The fruits, in the order of the arrangement's placements.
    """

    table: DiningTable
    """
    The table the fruits lie on.
    """

    world: World
    """
    The world holding the table and the fruits.
    """


@pytest.fixture
def fruit_table(table_world: tuple[World, DiningTable]) -> FruitTable:
    """
    Every fruit of the demo's arrangement, laid on the dining table of an empty world.
    """
    world, table = table_world
    environment = FruitsOnKitchenTable()
    return FruitTable(
        environment=environment,
        fruits=environment.lay_fruits_on(world=world, table=table),
        table=table,
        world=world,
    )


# %% Tissue solids


@pytest.mark.parametrize(
    "solid",
    [
        RevolvedSolid(radius=0.04, half_height=0.036, taper=0.12),
        RevolvedSolid(radius=0.036, half_height=0.052, taper=-0.3),
        BentTube(length=0.19, radius=0.018, bend_radius=0.16),
    ],
)
def test_tissue_solid_and_its_shell_are_closed(solid: TissueSolid) -> None:
    """
    A tissue solid and the shell hollowed from it are closed surfaces, and the shell
    holds the solid's volume less the volume of the solid shrunk by its thickness.
    """
    thickness = 0.003
    shell = solid.shell(thickness=thickness)

    assert solid.to_trimesh().is_watertight
    assert shell.is_watertight
    assert shell.volume == pytest.approx(
        solid.to_trimesh().volume - solid.shrunk(depth=thickness).to_trimesh().volume
    )


def test_wedges_of_a_solid_fill_their_share_of_it() -> None:
    """
    Wedges spanning the whole turn about a solid's axis fill the whole solid, up to
    their coarser division into triangles.
    """
    solid = RevolvedSolid(radius=0.034, half_height=0.032)
    count = 10
    wedges = [
        solid.wedge(angle=2 * math.pi / count, start_angle=2 * math.pi * number / count)
        for number in range(count)
    ]

    assert all(wedge.is_watertight for wedge in wedges)
    assert sum(wedge.volume for wedge in wedges) == pytest.approx(
        solid.to_trimesh().volume, rel=1e-2
    )


# %% Peel thickness


def test_peel_is_as_thick_as_its_class_records(
    table_world: tuple[World, DiningTable],
) -> None:
    """
    An orange's peel is drawn as thick as the centre of the thickness its class records.
    """
    world, table = table_world
    orange = OrangeModel(name="orange", ripeness_stage=RipenessStage.RIPE).spawn(
        world=world,
        parent=table.root,
        parent_T_fruit=HomogeneousTransformationMatrix3Dimensional(),
    )

    assert PeelThickness(
        peel_type=OrangePeel, unmeasured_thickness=0.0
    ).metres() == pytest.approx(orange.peel.physical_thickness.value.center())


def test_peel_without_a_recorded_thickness_takes_the_given_one() -> None:
    """
    A peel whose class records no thickness is drawn as thick as the model says.
    """
    assert PeelThickness(peel_type=Peel, unmeasured_thickness=0.002).metres() == 0.002


# %% Spawned fruits


def test_every_tissue_becomes_a_part_of_its_fruit(
    fruit_table: FruitTable,
) -> None:
    """
    Every tissue of each fruit model becomes one part of the fruit, of the tissue's part
    type, and hangs from the fruit.
    """
    environment, fruits = fruit_table.environment, fruit_table.fruits

    for placement, fruit in zip(environment.placements, fruits):
        model: FruitModel = placement.model
        assert sorted(type(part).__name__ for part in fruit.parts) == sorted(
            tissue.part_type.__name__ for tissue in model.tissues()
        )
        assert all(
            part.root.parent_kinematic_structure_entity == fruit.root
            for part in fruit.parts
        )


def test_fruits_are_of_their_models_class_and_ripeness(
    fruit_table: FruitTable,
) -> None:
    """
    Each fruit is of the class its model spawns and as ripe as the model says.
    """
    environment, fruits = fruit_table.environment, fruit_table.fruits

    assert [type(fruit) for fruit in fruits] == [
        placement.model.fruit_type for placement in environment.placements
    ]
    assert [fruit.ripeness.stage for fruit in fruits] == [
        placement.model.ripeness_stage for placement in environment.placements
    ]


def test_fruits_rest_on_the_table_top(
    fruit_table: FruitTable,
) -> None:
    """
    The lowest point of each fruit's outermost tissue touches the table top.
    """
    fruits, table, world = fruit_table.fruits, fruit_table.table, fruit_table.world
    top = (
        table.root.collision.bounding_box_collection_in_frame(
            reference_frame=world.root
        )
        .bounding_box()
        .max_z
    )

    for fruit in fruits:
        outermost = fruit.peel.root
        lowest = (
            outermost.collision.bounding_box_collection_in_frame(
                reference_frame=world.root
            )
            .bounding_box()
            .min_z
        )
        assert lowest == pytest.approx(top, abs=1e-3)


def test_apple_holds_one_seed_per_core_chamber(
    table_world: tuple[World, DiningTable],
) -> None:
    """
    An apple's seeds are its model's seed count, each inside its core.
    """
    world, table = table_world
    model = AppleModel(name="apple", ripeness_stage=RipenessStage.RIPE)
    apple = model.spawn(
        world=world,
        parent=table.root,
        parent_T_fruit=HomogeneousTransformationMatrix3Dimensional(),
    )
    core_box = apple.core.root.collision.bounding_box_collection_in_frame(
        reference_frame=apple.root
    ).bounding_box()

    assert len(apple.seeds) == model.seed_count
    for seed in apple.seeds:
        seed_box = seed.root.collision.bounding_box_collection_in_frame(
            reference_frame=apple.root
        ).bounding_box()
        assert core_box.min_x < seed_box.min_x and seed_box.max_x < core_box.max_x
        assert core_box.min_z < seed_box.min_z and seed_box.max_z < core_box.max_z


# %% Asking about the fruits


def fruit_types_answering(*, query: object) -> list[str]:
    """
    :param query: A query whose answers are annotations with a root.
    :return: The sorted class names of the answers.
    """
    return sorted(type(answer).__name__ for answer in query.tolist())


def test_fruits_with_a_pit_are_the_stone_fruits(
    fruit_table: FruitTable,
) -> None:
    """
    Asking for a fruit with a pit answers the fruits whose class has one.
    """
    fruits = fruit_table.fruits

    assert fruit_types_answering(
        query=a(Fruit)(pit=a(Pit)).from_(domain=fruits)
    ) == sorted(type(fruit).__name__ for fruit in fruits if isinstance(fruit, HasPit))


def test_fruits_without_seeds_are_those_holding_no_seed(
    fruit_table: FruitTable,
) -> None:
    """
    Asking for a fruit none of whose seeds is a seed answers every fruit without one.
    """
    fruits = fruit_table.fruits

    assert fruit_types_answering(
        query=a(Fruit)(seeds=none_is(Seed)).from_(domain=fruits)
    ) == sorted(
        type(fruit).__name__ for fruit in fruits if not fruit_seeds(fruit=fruit)
    )


def fruit_seeds(*, fruit: Fruit) -> list[Seed]:
    """
    :param fruit: A fruit.
    :return: Its seeds, none for a fruit whose class has no seeds.
    """
    return [part for part in fruit.parts if isinstance(part, Seed)]


def test_citrus_segments_are_found_through_their_fruit(
    fruit_table: FruitTable,
) -> None:
    """
    Asking for a citrus fruit with a segment answers the orange.
    """
    fruits = fruit_table.fruits

    assert fruit_types_answering(
        query=a(CitrusFruit)(citrus_segments=a(CitrusSegment)).from_(domain=fruits)
    ) == ["Orange"]


def test_fruits_lying_on_the_table_hang_from_it(
    fruit_table: FruitTable,
) -> None:
    """
    Asking for the fruits whose body hangs from the dining table answers every fruit.
    """
    fruits, table = fruit_table.fruits, fruit_table.table

    assert fruit_types_answering(
        query=a(Fruit)(
            root=a(Body)(parent_kinematic_structure_entity=table.root)
        ).from_(domain=fruits)
    ) == sorted(type(fruit).__name__ for fruit in fruits)


def test_overripe_apples_are_told_apart_by_ripeness(
    fruit_table: FruitTable,
) -> None:
    """
    Asking for an overripe apple answers only the apples whose ripeness is overripe.
    """
    fruits = fruit_table.fruits
    apple = an(Apple).from_(domain=fruits)

    answers = apple.where(apple.ripeness.stage == RipenessStage.OVERRIPE).tolist()

    assert answers == [
        fruit
        for fruit in fruits
        if isinstance(fruit, Apple) and fruit.ripeness.stage is RipenessStage.OVERRIPE
    ]


def test_fruits_with_a_seed_chamber(
    fruit_table: FruitTable,
) -> None:
    """
    Asking for a fruit with a seed chamber answers the cucumber and the tomato.
    """
    fruits = fruit_table.fruits

    assert fruit_types_answering(
        query=a(Fruit)(seed_chamber=a(SeedChamber)).from_(domain=fruits)
    ) == ["Cucumber", "Tomato"]


# %% The apartment


@pytest.mark.skipif(
    importlib.util.find_spec("ament_index_python") is None,
    reason="the apartment is read from the iai_garmi_apartment ROS package",
)
def test_apartment_has_every_fruit_on_its_kitchen_table() -> None:
    """
    The apartment's kitchen table carries one fruit per placement.
    """
    environment = FruitsOnKitchenTable()
    world = environment.create_world()
    [table] = [
        annotation
        for annotation in world.semantic_annotations
        if isinstance(annotation, DiningTable)
    ]

    assert len(
        a(Fruit)(root=a(Body)(parent_kinematic_structure_entity=table.root))
        .from_(domain=world.semantic_annotations)
        .tolist()
    ) == len(environment.placements)
