"""
Grounding a relational circuit into a mixture over the alternative structures a query
allows for its relations.
"""

from __future__ import annotations

import numpy as np
import pytest

from krrood.entity_query_language.exceptions import AlternativeValuesResolved
from krrood.entity_query_language.factories import a, one_of
from krrood.entity_query_language.query.match import Match
from krrood.probabilistic_models.learning.learning_method import LayeredLearning
from krrood.probabilistic_models.learning.structure.jpt.jpt import JointProbabilityTree
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    ImpossibleEvidenceError,
    NoPossibleStructureError,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.part_learning_methods import (
    PartLearningMethods,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
    RelationalProbabilisticCircuit,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.structure_mixture import (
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


def main_course() -> Match:
    return a(MainCourse)(calories=..., portion=...)


@pytest.fixture
def one_or_two_courses() -> Match:
    return a(Menu)(
        price=...,
        courses=one_of(
            [main_course()],
            [a(Starter)(calories=...), main_course()],
            [a(Dessert)(calories=..., sugar=...), main_course()],
        ),
    )


# %% the structures and their weights


def test_the_mixture_holds_the_possible_structures(menu_circuit, one_or_two_courses):
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    assert [
        structure.part_classes(relation_name="courses")
        for structure in mixture.structures
    ] == [[MainCourse], [Starter, MainCourse]]


def test_the_weights_of_an_ordered_relation_follow_its_chain(
    menu_circuit, one_or_two_courses
):
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    chain = menu_circuit.exchangeable_distribution_templates["courses"].part_class_chain
    order_probabilities = np.exp(
        [
            chain.log_probability(sequence=[MainCourse]),
            chain.log_probability(sequence=[Starter, MainCourse]),
        ]
    )
    assert mixture.probabilities == pytest.approx(
        order_probabilities / order_probabilities.sum()
    )


def test_the_weights_of_an_unordered_relation_follow_the_counts(plate_circuit):
    query = a(Plate)(
        diameter=...,
        garnishes=one_of(
            [a(Herb)(weight=...)],
            [a(Herb)(weight=...), a(Flower)(weight=..., petal_count=...)],
        ),
    )
    grounding = StructureGrounding(relational_circuit=plate_circuit)
    mixture = grounding.ground(query=query)
    relation = plate_circuit.exchangeable_distribution_templates["garnishes"].relation
    count_probabilities = np.exp(
        [
            grounding.counts_log_probability(
                counts=relation.counts_of_part_classes(part_classes=part_classes)
            )
            for part_classes in ([Herb], [Herb, Flower])
        ]
    )
    assert mixture.probabilities == pytest.approx(
        count_probabilities / count_probabilities.sum()
    )


def test_a_layered_circuit_weighs_the_structures_as_a_node_based_one(
    menu_circuit, layered_menu_circuit, one_or_two_courses
):
    node_based = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    layered = StructureGrounding(relational_circuit=layered_menu_circuit).ground(
        query=one_or_two_courses
    )
    assert layered.probabilities == pytest.approx(node_based.probabilities)


def test_each_structure_is_grounded_for_its_own_parts(menu_circuit, one_or_two_courses):
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    names = [
        {variable.name for variable in structure.circuit.variables}
        for structure in mixture.structures
    ]
    assert "Menu.courses[0].portion" in names[0]
    assert "Menu.courses[1].portion" in names[1]
    assert "Menu.courses[0].portion" not in names[1]


def test_a_query_without_alternatives_has_one_structure(menu_circuit):
    query = a(Menu)(price=..., courses=[main_course()])
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(query=query)
    assert len(mixture.structures) == 1
    assert mixture.probabilities == pytest.approx([1.0])


def test_a_query_of_impossible_structures_raises(menu_circuit):
    query = a(Menu)(
        price=...,
        courses=one_of([a(Dessert)(calories=..., sugar=...), main_course()]),
    )
    with pytest.raises(NoPossibleStructureError):
        StructureGrounding(relational_circuit=menu_circuit).ground(query=query)


# %% conditioning on evidence


def test_evidence_selects_the_structures_that_explain_it(
    menu_circuit, one_or_two_courses, kitchen
):
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    two_course_price = 2 * kitchen.price_per_course + 0.5
    conditioned = mixture.conditioned(evidence={"Menu.price": two_course_price})
    assert [
        structure.part_classes(relation_name="courses")
        for structure in conditioned.structures
    ] == [[Starter, MainCourse]]
    assert conditioned.probabilities == pytest.approx([1.0])


def test_evidence_no_structure_explains_raises(menu_circuit, one_or_two_courses):
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    with pytest.raises(ImpossibleEvidenceError):
        mixture.conditioned(evidence={"Menu.price": 1000.0})


def test_structures_are_drawn_by_their_weights(menu_circuit, one_or_two_courses):
    mixture = StructureGrounding(relational_circuit=menu_circuit).ground(
        query=one_or_two_courses
    )
    drawn = mixture.sample_structures(
        number_of_samples=2000, generator=np.random.default_rng(0)
    )
    share_with_starter = np.mean(
        [
            len(structure.part_classes(relation_name="courses")) == 2
            for structure in drawn
        ]
    )
    assert share_with_starter == pytest.approx(mixture.probabilities[1], abs=0.05)


# %% alternatives outside a structure grounding


def test_resolving_a_pattern_of_alternatives_raises(one_or_two_courses):
    with pytest.raises(AlternativeValuesResolved):
        one_or_two_courses.resolve()
