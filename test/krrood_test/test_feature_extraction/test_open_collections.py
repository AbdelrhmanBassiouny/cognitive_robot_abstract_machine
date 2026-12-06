"""
Relations a query leaves open with ``...``, grounded into a mixture over the structures
the relational circuit gives a probability: counts of part classes for a set, sequences
of part classes for a list.
"""

from __future__ import annotations

import itertools
from collections import Counter

import numpy as np
import pytest
from scipy.special import gammaln

from krrood.entity_query_language.factories import a
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    OpenRelationNotGroundableError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
    RelationalProbabilisticCircuit,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.structure_mixture import (
    OpenStructureLimits,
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
def plate_mixture(plate_circuit):
    return StructureGrounding(relational_circuit=plate_circuit).ground(
        query=a(Plate)(diameter=..., garnishes=...)
    )


@pytest.fixture
def menu_mixture(menu_circuit):
    return StructureGrounding(relational_circuit=menu_circuit).ground(
        query=a(Menu)(price=..., courses=...)
    )


# %% a set relation left open


def test_an_open_set_relation_allows_the_counts_of_the_training_instances(
    plate_mixture, plates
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
            structure.part_classes(relation_name="garnishes").count(Herb),
            structure.part_classes(relation_name="garnishes").count(Flower),
        )
        for structure in plate_mixture.structures
    }
    assert structure_counts == seen_counts


def test_the_structures_of_an_open_relation_weigh_by_their_counts(
    plate_mixture, plate_circuit
):
    grounding = StructureGrounding(relational_circuit=plate_circuit)
    relation = plate_circuit.exchangeable_distribution_templates["garnishes"].relation
    count_probabilities = np.exp(
        [
            grounding.counts_log_probability(
                counts=relation.counts_of_part_classes(
                    part_classes=structure.part_classes(relation_name="garnishes")
                )
            )
            for structure in plate_mixture.structures
        ]
    )
    assert plate_mixture.probabilities == pytest.approx(
        count_probabilities / count_probabilities.sum()
    )


def test_the_limits_keep_the_structures_of_an_allowed_number_of_parts(
    plate_circuit, plate_mixture
):
    mixture = StructureGrounding(
        relational_circuit=plate_circuit,
        open_structure_limits=OpenStructureLimits(
            minimum_number_of_parts=1, maximum_number_of_parts=1
        ),
    ).ground(query=a(Plate)(diameter=..., garnishes=...))
    assert {
        tuple(structure.part_classes(relation_name="garnishes"))
        for structure in mixture.structures
    } == {
        tuple(structure.part_classes(relation_name="garnishes"))
        for structure in plate_mixture.structures
        if len(structure.part_classes(relation_name="garnishes")) == 1
    }


def test_the_parts_of_an_open_relation_are_left_to_be_drawn(plate_mixture):
    structure = next(
        structure
        for structure in plate_mixture.structures
        if Flower in structure.part_classes(relation_name="garnishes")
    )
    flower_index = structure.part_classes(relation_name="garnishes").index(Flower)
    names = {variable.name for variable in structure.circuit.variables}
    assert f"Plate.garnishes[{flower_index}].petal_count" in names


# %% the density of the parts of a set


def test_the_parts_of_a_set_get_the_constant_of_their_count(plate_mixture):
    for structure in plate_mixture.structures:
        counts = Counter(structure.part_classes(relation_name="garnishes")).values()
        assert structure.set_density_log_constant == pytest.approx(
            sum(gammaln(count + 1) for count in counts)
        )


def test_the_volume_of_a_set_element_scales_the_constant(plate_circuit):
    set_element_volume = 2.0
    mixture = StructureGrounding(
        relational_circuit=plate_circuit, set_element_volume=set_element_volume
    ).ground(query=a(Plate)(diameter=..., garnishes=...))
    for structure in mixture.structures:
        part_classes = structure.part_classes(relation_name="garnishes")
        counts = Counter(part_classes).values()
        assert structure.set_density_log_constant == pytest.approx(
            sum(gammaln(count + 1) for count in counts)
            + len(part_classes) * np.log(set_element_volume)
        )


def test_the_density_of_a_structure_includes_its_constant(plate_mixture):
    structure = plate_mixture.most_probable_structure()
    [sample] = structure.circuit.sample(1)
    point = {
        variable.name: sample[index]
        for index, variable in enumerate(structure.circuit.variables)
    }
    [log_likelihood] = structure.circuit.log_likelihood(events=np.array([sample]))
    assert structure.log_density(point=point) == pytest.approx(
        structure.log_weight + log_likelihood + structure.set_density_log_constant
    )


# %% a list relation left open


def test_an_open_list_relation_allows_the_orders_its_chain_gives(menu_mixture):
    assert {
        tuple(structure.part_classes(relation_name="courses"))
        for structure in menu_mixture.structures
    } == {
        (MainCourse,),
        (Starter, MainCourse),
        (MainCourse, Dessert),
        (Starter, MainCourse, Dessert),
    }


def test_the_orders_of_an_open_list_relation_weigh_by_the_chain(
    menu_mixture, menu_circuit
):
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    assert menu_mixture.probabilities == pytest.approx(
        np.exp(
            [
                chain.log_probability(
                    sequence=structure.part_classes(relation_name="courses")
                )
                for structure in menu_mixture.structures
            ]
        )
    )


def test_the_parts_of_a_list_get_no_constant(menu_mixture):
    assert {
        structure.set_density_log_constant for structure in menu_mixture.structures
    } == {0.0}


def test_the_limits_keep_the_most_probable_orders(menu_circuit):
    limits = OpenStructureLimits(maximum_number_of_structures=2)
    mixture = StructureGrounding(
        relational_circuit=menu_circuit, open_structure_limits=limits
    ).ground(query=a(Menu)(price=..., courses=...))
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    assert [
        tuple(structure.part_classes(relation_name="courses"))
        for structure in mixture.structures
    ] == chain.most_probable_sequences(
        minimum_remaining_probability=limits.minimum_remaining_probability,
        maximum_number_of_sequences=limits.maximum_number_of_structures,
    )


def test_the_chain_enumerates_its_sequences_most_probable_first(menu_circuit):
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    sequences = chain.most_probable_sequences(
        minimum_remaining_probability=0.0, maximum_number_of_sequences=10
    )
    log_probabilities = [
        chain.log_probability(sequence=sequence) for sequence in sequences
    ]
    assert len(sequences) == 4
    assert log_probabilities == sorted(log_probabilities, reverse=True)


def test_the_chain_enumerates_only_sequences_of_an_allowed_number_of_parts(
    menu_circuit,
):
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    every_sequence = chain.most_probable_sequences(
        minimum_remaining_probability=0.0, maximum_number_of_sequences=10
    )
    assert chain.most_probable_sequences(
        minimum_remaining_probability=0.0,
        maximum_number_of_sequences=10,
        minimum_number_of_parts=2,
        maximum_number_of_parts=2,
    ) == [sequence for sequence in every_sequence if len(sequence) == 2]


def test_the_chain_enumerates_no_sequence_of_parts_when_none_is_allowed(menu_circuit):
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    assert (
        chain.most_probable_sequences(
            minimum_remaining_probability=0.0,
            maximum_number_of_sequences=10,
            minimum_number_of_parts=1,
            maximum_number_of_parts=0,
        )
        == []
    )


def test_the_chain_enumerates_only_the_empty_sequence_for_no_parts(menu_circuit):
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    assert chain.most_probable_sequences(
        minimum_remaining_probability=0.0,
        maximum_number_of_sequences=10,
        maximum_number_of_parts=0,
    ) == ([()] if chain.empty_probability > 0.0 else [])


def test_the_probability_of_a_number_of_parts_is_that_of_its_sequences(menu_circuit):
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    probabilities = chain.number_of_parts_probabilities(maximum_number_of_parts=3)
    for number_of_parts, probability in enumerate(probabilities):
        assert probability == pytest.approx(
            sum(
                np.exp(chain.log_probability(sequence=sequence))
                for sequence in itertools.product(
                    chain.part_classes, repeat=number_of_parts
                )
            )
        )


# %% an open relation outside a structure grounding


def test_grounding_an_open_relation_into_one_circuit_raises(menu_circuit):
    query = a(Menu)(price=..., courses=...)
    query.resolve()
    with pytest.raises(OpenRelationNotGroundableError):
        menu_circuit.ground(query)
