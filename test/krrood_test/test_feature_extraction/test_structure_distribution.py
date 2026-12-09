"""
The distribution over the alternative structures a query allows for the relations of a
relational circuit, and drawing the structure before the parameters.
"""

from __future__ import annotations

import numpy as np
import pytest

from krrood.entity_query_language.factories import a, not_, or_, type_, variable
from krrood.entity_query_language.query.match import Match
from krrood.parametrization.model_registries import RelationalCircuitRegistry
from krrood.parametrization.probabilistic_backend import ProbabilisticBackend
from krrood.probabilistic_models.learning.learning_method import LayeredLearning
from krrood.probabilistic_models.learning.structure.jpt.jpt import JointProbabilityTree
from krrood.probabilistic_models.probabilistic_circuit.relational.exceptions import (
    AlternativeIsNotAPatternError,
    NoPossibleStructureError,
    SameStructureTwiceError,
    UnsupportedConditionOnOpenStructureError,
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
from ..story import part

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


# %% constraining the structure


def structures_of_courses(structures) -> set[tuple[type, ...]]:
    """
    :return: The classes of the courses of every structure of the distribution.
    """
    return {
        tuple(part_classes(structure, relation_name="courses"))
        for structure in structures.structures
    }


def open_structures_of_courses(menu_circuit) -> set[tuple[type, ...]]:
    """
    :return: The classes of the courses of every structure of a menu left open.
    """
    return structures_of_courses(
        StructureGrounding(relational_circuit=menu_circuit).ground(
            query=a(Menu)(..., courses=...)
        )
    )


def test_a_condition_on_the_class_of_a_part_keeps_the_structures_that_satisfy_it(
    menu_circuit,
):
    menu = a(Menu)(..., courses=...)
    menu.where(type_(menu.courses[0]) == Starter)
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=menu)
    assert structures_of_courses(structures) == {
        courses
        for courses in open_structures_of_courses(menu_circuit)
        if courses[0] is Starter
    }


def test_the_structures_that_satisfy_a_condition_keep_their_relative_probabilities(
    menu_circuit,
):
    menu = a(Menu)(..., courses=...)
    menu.where(type_(menu.courses[0]) == Starter)
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=menu)
    sequences = [
        part_classes(structure, relation_name="courses")
        for structure in structures.structures
    ]
    order_probabilities = np.exp(
        menu_circuit.exchangeable_distribution_templates[
            "courses"
        ].order_log_probabilities(sequences=sequences)
    )
    assert structures.probabilities == pytest.approx(
        order_probabilities / order_probabilities.sum()
    )


def test_conditions_on_part_classes_combine_as_propositions(menu_circuit):
    menu = a(Menu)(..., courses=...)
    menu.where(
        or_(
            type_(menu.courses[0]) == MainCourse,
            not_(type_(menu.courses[2]) == Dessert),
        )
    )
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=menu)
    assert structures_of_courses(structures) == {
        courses
        for courses in open_structures_of_courses(menu_circuit)
        if courses[0] is MainCourse or courses[2:3] != (Dessert,)
    }


def test_a_condition_on_a_position_past_the_last_part_bounds_the_parts(menu_circuit):
    menu = a(Menu)(..., courses=...)
    menu.where(type_(menu.courses[1]) != MainCourse, type_(menu.courses[1]) != Dessert)
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=menu)
    assert structures_of_courses(structures) == {
        courses
        for courses in open_structures_of_courses(menu_circuit)
        if len(courses) < 2
    }


def test_a_condition_on_something_else_than_part_classes_raises(menu_circuit):
    menu = a(Menu)(..., courses=...)
    menu.where(menu.price > 3.0)
    with pytest.raises(UnsupportedConditionOnOpenStructureError):
        StructureGrounding(relational_circuit=menu_circuit).ground(query=menu)


def test_a_list_ending_in_an_ellipsis_begins_with_its_parts(menu_circuit):
    query = a(Menu)(..., courses=[a(Starter)(...), ...])
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=query)
    assert structures_of_courses(structures) == {
        courses
        for courses in open_structures_of_courses(menu_circuit)
        if courses[0] is Starter
    }


def test_a_list_beginning_with_an_ellipsis_ends_with_its_parts(menu_circuit):
    query = a(Menu)(..., courses=[..., a(Dessert)(...)])
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=query)
    assert structures_of_courses(structures) == {
        courses
        for courses in open_structures_of_courses(menu_circuit)
        if courses[-1] is Dessert
    }


def test_a_stated_part_of_a_partly_open_list_keeps_its_pattern(menu_circuit):
    starter = a(Starter)(calories=300.0)
    query = a(Menu)(..., courses=[starter, ...])
    structures = StructureGrounding(relational_circuit=menu_circuit).ground(query=query)
    assert all(
        structure._kwargs_["courses"][0] is starter
        for structure in structures.structures
    )


def test_a_partly_open_unordered_relation_holds_its_parts(plate_circuit):
    grounding = StructureGrounding(relational_circuit=plate_circuit)
    open_structures = grounding.ground(query=a(Plate)(..., garnishes=...))
    structures = grounding.ground(query=a(Plate)(..., garnishes=[a(Flower)(...), ...]))

    def garnish_counts(distribution) -> set[tuple[int, int]]:
        return {
            (classes.count(Herb), classes.count(Flower))
            for classes in (
                part_classes(structure, relation_name="garnishes")
                for structure in distribution.structures
            )
        }

    assert garnish_counts(structures) == {
        counts for counts in garnish_counts(open_structures) if counts[1] >= 1
    }


def test_the_backend_draws_instances_that_satisfy_a_condition_on_part_classes(
    menu_circuit,
):
    backend = ProbabilisticBackend(
        model_registry=RelationalCircuitRegistry(
            relational_probabilistic_circuit=menu_circuit
        )
    )
    menu = a(Menu)(..., courses=...)
    menu.where(type_(menu.courses[0]) == Starter)
    menus = list(menu.limit(n=20).evaluate(backend=backend))
    assert len(menus) == 20
    assert {type(menu.courses[0]) for menu in menus} == {Starter}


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


@pytest.mark.story(
    "A kitchen is asked for a menu whose shape is left open",
    goal="Understand how the backend answers a question that leaves the shape of its answer open.",
    result="A menu is asked for and its courses are left open. What comes back?",
)
def test_the_backend_draws_instances_of_the_structures_of_alternatives(kitchen):
    with part(
        "What does the kitchen know before anyone asks?",
        why="A shape nobody stated can only be chosen among shapes that are known.",
        answer="A model fitted on 40 served menus: which shapes exist and how often each was served.",
        draws={"of": "RelationalProbabilisticCircuit.fit", "read": "given.instances", "tiles": "courses", "tally": True},
    ):
        served_menus = kitchen.menus(count=40, seed=0)
        menu_circuit = RelationalProbabilisticCircuit().fit(instances=served_menus)
    with part(
        "What is asked of it?",
        why="With the model learned, a question can leave the shape open.",
        answer="A menu of one of three shapes: a main course alone, a starter and a main course, or a dessert and a main course; which one is not said.",
        draws={"of": "StructureGrounding.alternatives", "tiles": "_kwargs_.courses._declared_type_"},
        example="query",
    ):
        question = one_or_two_courses()
    with part(
        "How does one question with many possible shapes become menus?",
        why="The model and the question are both known; the backend brings them together.",
        answer="The backend asks its registry for the shapes the question allows and draws 20 menus from them.",
    ):
        backend = ProbabilisticBackend(
            model_registry=RelationalCircuitRegistry(
                relational_probabilistic_circuit=menu_circuit
            ),
            number_of_samples=20,
        )
        with part(
            "Which shapes does the question allow, and how often was each served?",
            why="A shape can only be drawn if the question allows it, and it is drawn as often as it was served.",
            answer="The question allows three shapes; the one never served drops out, the other two are equally likely.",
            draws={"of": "StructureGrounding.weighed_structures", "tiles": "part_classes.courses", "share": "log_weight", "struck": "never served"},
        ):
            shapes = backend.structure_distribution(expression=question)
        with part(
            "How does each menu get its shape?",
            why="Each menu needs one of the allowed shapes before anything is cooked.",
            answer="A die over the shapes is rolled once per menu, and each roll is cooked into a menu.",
            draws={"of": "StructureDistribution.sample_structures", "tiles": "query._kwargs_.courses._declared_type_", "dots": "number_of_draws"},
        ):
            menus = list(backend.evaluate(expression=question))
    with part(
        "Does every menu have a shape the question allowed?",
        why="Drawing a shape must never leave what the question allows.",
        answer="20 menus come back, each a main course alone or a starter and a main course.",
        draws={"of": "ProbabilisticBackend._evaluate_drawn_structures", "read": "gave", "tiles": "courses", "tally": True},
        example="result",
    ):
        assert len(menus) == 20
        assert len(shapes.structures) == 2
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
