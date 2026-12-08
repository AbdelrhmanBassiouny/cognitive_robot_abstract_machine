"""
Relations a query leaves open with ``...``, weighed into a distribution over the
structures the relational circuit gives a probability: counts of part classes for a set,
sequences of part classes for a list.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from krrood.entity_query_language.factories import a
from krrood.entity_query_language.query.match import Match
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    OpenRelationNotGroundableError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.open_structure_limits import (
    OpenStructureLimits,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
    RelationalProbabilisticCircuit,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.structure_distribution import (
    StructureGrounding,
)

from ..dataset.ordered_and_unordered_parts import (
    Dessert,
    Flower,
    Herb,
    Kitchen,
    MainCourse,
    Menu,
    Plate,
    Starter,
)

# %% fixtures


@pytest.fixture
def kitchen() -> Kitchen:
    return Kitchen()


@pytest.fixture
def plates(kitchen: Kitchen) -> list[Plate]:
    return kitchen.plates(count=30, seed=0)


@pytest.fixture
def plate_circuit(plates: list[Plate]) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit().fit(instances=plates)


@pytest.fixture
def menu_circuit(kitchen: Kitchen) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit().fit(
        instances=kitchen.menus(count=40, seed=0)
    )


@pytest.fixture
def plate_structures(plate_circuit):
    return StructureGrounding(relational_circuit=plate_circuit).ground(
        query=a(Plate)(diameter=..., garnishes=...)
    )


@pytest.fixture
def menu_structures(menu_circuit):
    return StructureGrounding(relational_circuit=menu_circuit).ground(
        query=a(Menu)(price=..., courses=...)
    )


def part_classes(structure: Match, *, relation_name: str) -> list[type]:
    """
    :return: The class of every part the structure gives the relation, in order.
    """
    return [part._type_ for part in structure._kwargs_[relation_name]]


# %% a set relation left open


def test_an_open_set_relation_allows_the_counts_of_the_training_instances(
    plate_structures, plates
):
    seen_counts = {
        (
            sum(isinstance(garnish, Herb) for garnish in plate.garnishes),
            sum(isinstance(garnish, Flower) for garnish in plate.garnishes),
        )
        for plate in plates
    }
    structure_counts = {
        (
            part_classes(structure, relation_name="garnishes").count(Herb),
            part_classes(structure, relation_name="garnishes").count(Flower),
        )
        for structure in plate_structures.structures
    }
    assert structure_counts == seen_counts


def test_the_structures_of_an_open_relation_weigh_by_their_counts(
    plate_structures, plate_circuit
):
    grounding = StructureGrounding(relational_circuit=plate_circuit)
    relation = plate_circuit.exchangeable_distribution_templates["garnishes"].relation
    count_probabilities = np.exp(
        [
            grounding.counts_log_probability(
                counts=relation.counts_of_part_classes(
                    part_classes=part_classes(structure, relation_name="garnishes")
                )
            )
            for structure in plate_structures.structures
        ]
    )
    assert plate_structures.probabilities == pytest.approx(
        count_probabilities / count_probabilities.sum()
    )


def test_the_limits_keep_the_structures_of_an_allowed_number_of_parts(
    plate_circuit, plate_structures
):
    structures = StructureGrounding(
        relational_circuit=plate_circuit,
        open_structure_limits=OpenStructureLimits(
            minimum_number_of_parts=1, maximum_number_of_parts=1
        ),
    ).ground(query=a(Plate)(diameter=..., garnishes=...))
    assert {
        tuple(part_classes(structure, relation_name="garnishes"))
        for structure in structures.structures
    } == {
        tuple(part_classes(structure, relation_name="garnishes"))
        for structure in plate_structures.structures
        if len(part_classes(structure, relation_name="garnishes")) == 1
    }


def test_the_parts_of_an_open_relation_are_left_to_be_drawn(plate_structures):
    flower = next(
        part
        for structure in plate_structures.structures
        for part in structure._kwargs_["garnishes"]
        if part._type_ is Flower
    )
    assert flower._kwargs_ == {
        flower_field.name: ... for flower_field in dataclasses.fields(Flower)
    }


# %% a list relation left open


def test_an_open_list_relation_allows_the_orders_its_chain_gives(menu_structures):
    assert {
        tuple(part_classes(structure, relation_name="courses"))
        for structure in menu_structures.structures
    } == {
        (MainCourse,),
        (Starter, MainCourse),
        (MainCourse, Dessert),
        (Starter, MainCourse, Dessert),
    }


def test_the_orders_of_an_open_list_relation_weigh_by_the_chain(
    menu_structures, menu_circuit
):
    order_probabilities = np.exp(
        menu_circuit.exchangeable_distribution_templates[
            "courses"
        ].order_log_probabilities(
            sequences=[
                part_classes(structure, relation_name="courses")
                for structure in menu_structures.structures
            ]
        )
    )
    assert menu_structures.probabilities == pytest.approx(
        order_probabilities / order_probabilities.sum()
    )


def test_the_limits_keep_the_most_probable_orders(menu_circuit, menu_structures):
    structures = StructureGrounding(
        relational_circuit=menu_circuit,
        open_structure_limits=OpenStructureLimits(maximum_number_of_structures=2),
    ).ground(query=a(Menu)(price=..., courses=...))
    most_probable_first = np.argsort(-menu_structures.probabilities, kind="stable")
    assert [
        part_classes(structure, relation_name="courses")
        for structure in structures.structures
    ] == [
        part_classes(menu_structures.structures[index], relation_name="courses")
        for index in most_probable_first[:2]
    ]


# %% the orders of an open list relation


@pytest.fixture
def courses_template(menu_circuit):
    return menu_circuit.exchangeable_distribution_templates["courses"]


def test_the_open_orders_come_most_probable_first(menu_circuit, courses_template):
    sequences = courses_template.part_classes_left_open(
        class_circuit=menu_circuit.class_probabilistic_circuit,
        limits=OpenStructureLimits(
            minimum_remaining_probability=0.0, maximum_number_of_structures=10
        ),
    )
    log_probabilities = courses_template.order_log_probabilities(sequences=sequences)
    assert len(sequences) == 4
    assert list(log_probabilities) == sorted(log_probabilities, reverse=True)


def test_the_open_orders_have_an_allowed_number_of_parts(
    menu_circuit, courses_template
):
    every_sequence = courses_template.part_classes_left_open(
        class_circuit=menu_circuit.class_probabilistic_circuit,
        limits=OpenStructureLimits(
            minimum_remaining_probability=0.0, maximum_number_of_structures=10
        ),
    )
    assert courses_template.part_classes_left_open(
        class_circuit=menu_circuit.class_probabilistic_circuit,
        limits=OpenStructureLimits(
            minimum_remaining_probability=0.0,
            maximum_number_of_structures=10,
            minimum_number_of_parts=2,
            maximum_number_of_parts=2,
        ),
    ) == [sequence for sequence in every_sequence if len(sequence) == 2]


def test_no_open_order_has_parts_when_none_is_allowed(menu_circuit, courses_template):
    assert (
        courses_template.part_classes_left_open(
            class_circuit=menu_circuit.class_probabilistic_circuit,
            limits=OpenStructureLimits(
                minimum_number_of_parts=1, maximum_number_of_parts=0
            ),
        )
        == []
    )


def test_the_only_open_order_without_parts_is_the_empty_one(
    menu_circuit, courses_template
):
    assert courses_template.part_classes_left_open(
        class_circuit=menu_circuit.class_probabilistic_circuit,
        limits=OpenStructureLimits(maximum_number_of_parts=0),
    ) == ([()] if courses_template.part_class_chain.empty_probability > 0.0 else [])


# %% an open relation outside a structure grounding


def test_grounding_an_open_relation_into_one_circuit_raises(menu_circuit):
    query = a(Menu)(price=..., courses=...)
    query.resolve()
    with pytest.raises(OpenRelationNotGroundableError):
        menu_circuit.ground(query)
