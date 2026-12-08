"""
The distribution over the alternative structures a query allows for the relations of a
relational circuit, and drawing the structure before the parameters.
"""

from __future__ import annotations

import numpy as np
import pytest

from krrood.entity_query_language.factories import a, or_, variable
from krrood.entity_query_language.query.match import Match
from krrood.parametrization.model_registries import RelationalCircuitRegistry
from krrood.parametrization.probabilistic_backend import ProbabilisticBackend
from krrood.probabilistic_models.learning.learning_method import LayeredLearning
from krrood.probabilistic_models.learning.structure.jpt.jpt import JointProbabilityTree
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    AlternativeIsNotAPatternError,
    NoPossibleStructureError,
    SameStructureTwiceError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.part_learning_methods import (
    PartLearningMethods,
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
def menu_circuit(kitchen: Kitchen) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit().fit(
        instances=kitchen.menus(count=40, seed=0)
    )


@pytest.fixture
def layered_menu_circuit(kitchen: Kitchen) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit(
        learning_method=LayeredLearning(JointProbabilityTree()),
        part_learning_methods=PartLearningMethods(
            LayeredLearning(JointProbabilityTree())
        ),
    ).fit(instances=kitchen.menus(count=40, seed=0))


@pytest.fixture
def plate_circuit(kitchen: Kitchen) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit().fit(
        instances=kitchen.plates(count=30, seed=0)
    )


def one_or_two_courses() -> Match:
    return or_(
        a(Menu)(..., courses=[a(MainCourse)(...)]),
        a(Menu)(..., courses=[a(Starter)(...), a(MainCourse)(...)]),
        a(Menu)(..., courses=[a(Dessert)(...), a(MainCourse)(...)]),
    )


def part_classes(structure: Match, *, relation_name: str) -> list[type]:
    """
    :return: The class of every part the structure gives the relation, in order.
    """
    return [part._type_ for part in structure._kwargs_[relation_name]]


# %% the structures and their probabilities


def test_the_distribution_holds_the_possible_structures(menu_circuit):
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses()
    )
    assert [
        part_classes(structure, relation_name="courses")
        for structure in structures.structures
    ] == [[MainCourse], [Starter, MainCourse]]


def test_the_probabilities_of_an_ordered_relation_follow_its_chain(menu_circuit):
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses()
    )
    order_probabilities = np.exp(
        menu_circuit.exchangeable_distribution_templates[
            "courses"
        ].order_log_probabilities(sequences=[[MainCourse], [Starter, MainCourse]])
    )
    assert structures.probabilities == pytest.approx(
        order_probabilities / order_probabilities.sum()
    )


def test_the_probabilities_of_an_unordered_relation_follow_the_counts(plate_circuit):
    query = or_(
        a(Plate)(..., garnishes=[a(Herb)(...)]),
        a(Plate)(..., garnishes=[a(Herb)(...), a(Flower)(...)]),
    )
    grounding = StructureGrounding(relational_circuit=plate_circuit)
    structures = grounding.ground(query=query)
    relation = plate_circuit.exchangeable_distribution_templates["garnishes"].relation
    count_probabilities = np.exp(
        [
            grounding.counts_log_probability(
                counts=relation.counts_of_part_classes(part_classes=classes)
            )
            for classes in ([Herb], [Herb, Flower])
        ]
    )
    assert structures.probabilities == pytest.approx(
        count_probabilities / count_probabilities.sum()
    )


def test_a_layered_circuit_weighs_the_structures_as_a_node_based_one(
    menu_circuit, layered_menu_circuit
):
    node_based = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses()
    )
    layered = StructureGrounding(relational_circuit=layered_menu_circuit).ground(
        query=one_or_two_courses()
    )
    assert layered.probabilities == pytest.approx(node_based.probabilities)


def test_a_query_without_alternatives_has_one_structure(menu_circuit):
    query = a(Menu)(..., courses=[a(MainCourse)(...)])
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=query)
    assert structures.structures == [query]
    assert structures.probabilities == pytest.approx([1.0])


def test_a_query_of_impossible_structures_raises(menu_circuit):
    query = a(Menu)(..., courses=[a(Dessert)(...), a(MainCourse)(...)])
    with pytest.raises(NoPossibleStructureError):
        StructureGrounding(relational_circuit=menu_circuit).ground(query=query)


def test_two_alternatives_of_one_structure_raise(menu_circuit):
    query = or_(
        a(Menu)(price=1.0, courses=[a(MainCourse)(...)]),
        a(Menu)(price=2.0, courses=[a(MainCourse)(...)]),
    )
    with pytest.raises(SameStructureTwiceError):
        StructureGrounding(relational_circuit=menu_circuit).ground(query=query)


def test_an_alternative_that_is_no_pattern_raises(menu_circuit):
    query = or_(
        a(Menu)(..., courses=[a(MainCourse)(...)]),
        variable(Menu, domain=[]).price > 3.0,
    )
    with pytest.raises(AlternativeIsNotAPatternError):
        StructureGrounding(relational_circuit=menu_circuit).ground(query=query)


# %% the circuit over the structures


def test_the_circuit_conditions_the_structures_on_a_part(menu_circuit):
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses()
    )
    first_course = structures.circuit.get_variable_by_name("Menu.courses[0]")
    conditioned = structures.circuit.log_conditional({first_course: Starter})
    assert np.exp(
        conditioned.distribution.log_likelihood(
            events=np.array(list(structures.structure_queries), dtype=object)
        )
    ) == pytest.approx([0.0, 1.0])


def test_structures_are_drawn_by_their_probabilities(menu_circuit):
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses()
    )
    np.random.seed(0)
    drawn = {
        len(part_classes(structure.query, relation_name="courses")): (
            structure.number_of_draws
        )
        for structure in structures.sample_structures(number_of_samples=2000)
    }
    assert drawn[2] / 2000 == pytest.approx(structures.probabilities[1], abs=0.05)


def test_the_most_probable_structure_has_the_highest_probability(menu_circuit):
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses()
    )
    assert (
        structures.most_probable_structure()
        is structures.structures[int(np.argmax(structures.probabilities))]
    )


# %% drawing the structure before the parameters


def test_the_backend_draws_instances_of_the_structures_of_alternatives(menu_circuit):
    backend = ProbabilisticBackend(
        model_registry=RelationalCircuitRegistry(
            relational_probabilistic_circuit=menu_circuit
        ),
        number_of_samples=20,
    )
    menus = list(backend.evaluate(expression=one_or_two_courses()))
    assert len(menus) == 20
    assert {tuple(type(course) for course in menu.courses) for menu in menus} <= {
        (MainCourse,),
        (Starter, MainCourse),
    }


def test_the_backend_draws_instances_of_an_open_relation(menu_circuit):
    backend = ProbabilisticBackend(
        model_registry=RelationalCircuitRegistry(
            relational_probabilistic_circuit=menu_circuit
        )
    )
    menus = list(a(Menu)(...).limit(n=30).evaluate(backend=backend))
    assert len(menus) == 30
    assert {tuple(type(course) for course in menu.courses) for menu in menus} <= {
        (MainCourse,),
        (Starter, MainCourse),
        (MainCourse, Dessert),
        (Starter, MainCourse, Dessert),
    }
