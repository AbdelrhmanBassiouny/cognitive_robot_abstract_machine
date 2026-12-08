"""
The declared collection type of a relation decides whether the order of its parts is
learned: a list or a tuple is ordered, a set is not.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from sqlalchemy import select

from krrood.adapters.json_serializer import from_json, to_json
from krrood.entity_query_language.factories import a
from krrood.ormatic.data_access_objects.helper import to_dao
from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
    OrderedDistributionTemplate,
    RelationalProbabilisticCircuit,
    UnorderedDistributionTemplate,
)

from ..dataset.ordered_and_unordered_parts import (
    Dessert,
    Flower,
    Herb,
    Kitchen,
    MainCourse,
    Menu,
    Restaurant,
    Starter,
)

# %% fixtures


@pytest.fixture
def kitchen() -> Kitchen:
    return Kitchen()


@pytest.fixture
def menus(kitchen: Kitchen) -> list[Menu]:
    return kitchen.menus(count=40, seed=0)


@pytest.fixture
def menu_circuit(menus: list[Menu]) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit().fit(instances=menus)


@pytest.fixture
def plate_circuit(kitchen: Kitchen) -> RelationalProbabilisticCircuit:
    return RelationalProbabilisticCircuit().fit(
        instances=kitchen.plates(count=30, seed=0)
    )


@pytest.fixture
def courses_template(menu_circuit) -> OrderedDistributionTemplate:
    return menu_circuit.exchangeable_distribution_templates["courses"]


# %% which relations are ordered


def test_a_list_relation_is_ordered(courses_template):
    assert courses_template.relation.is_ordered
    assert isinstance(courses_template, OrderedDistributionTemplate)


def test_a_set_relation_is_unordered(plate_circuit):
    template = plate_circuit.exchangeable_distribution_templates["garnishes"]
    assert not template.relation.is_ordered
    assert isinstance(template, UnorderedDistributionTemplate)


def test_the_parts_of_a_set_relation_get_a_template_per_class(plate_circuit):
    template = plate_circuit.exchangeable_distribution_templates["garnishes"]
    assert {
        part_class_template.class_
        for part_class_template in template.part_class_templates
    } == {Herb, Flower}


# %% the chain over the classes of the parts


def chain_probabilities(
    template: OrderedDistributionTemplate,
    *,
    sequences: list[list[type]],
    number_of_positions: int,
) -> np.ndarray:
    """
    :return: The probability the circuit of the chain over that many positions gives
        every sequence.
    """
    circuit = template.part_class_chain.to_circuit(
        positions=template.relation.position_variables(
            number_of_positions=number_of_positions
        )
    )
    return np.exp(
        circuit.log_likelihood(
            events=np.array(
                [
                    template.relation.positions_of_part_classes(
                        part_classes=sequence, number_of_positions=number_of_positions
                    )
                    for sequence in sequences
                ],
                dtype=object,
            )
        )
    )


def test_the_chain_learns_which_class_comes_first(courses_template, menus):
    first_part = {
        first_part.part_class: first_part.probability
        for first_part in courses_template.part_class_chain.first_part_probabilities
    }
    starts_with_starter = np.mean([type(menu.courses[0]) is Starter for menu in menus])
    assert first_part[Starter] == starts_with_starter
    assert first_part[MainCourse] == pytest.approx(1 - starts_with_starter)
    assert first_part[Dessert] == 0.0


def test_the_chain_learns_which_class_follows_which(courses_template):
    transition = {
        (transition.predecessor_class, transition.successor_class): (
            transition.probability
        )
        for transition in courses_template.part_class_chain.transitions
    }
    assert transition[Starter, MainCourse] == 1.0
    assert transition[MainCourse, Starter] == 0.0


def test_the_chain_learns_where_a_sequence_ends(courses_template, menus):
    last_part = {
        last_part.part_class: last_part.probability
        for last_part in courses_template.part_class_chain.last_part_probabilities
    }
    without_dessert = np.mean([type(menu.courses[-1]) is MainCourse for menu in menus])
    assert last_part[MainCourse] == pytest.approx(without_dessert)
    assert last_part[Dessert] == 1.0
    assert last_part[Starter] == 0.0


def test_the_chain_learns_the_most_parts_of_a_training_instance(
    courses_template, menus
):
    assert courses_template.part_class_chain.maximum_number_of_parts == max(
        len(menu.courses) for menu in menus
    )


def test_the_circuit_of_the_chain_gives_the_orders_seen_all_probability(
    courses_template,
):
    orders = [
        [MainCourse],
        [Starter, MainCourse],
        [MainCourse, Dessert],
        [Starter, MainCourse, Dessert],
    ]
    assert chain_probabilities(
        courses_template, sequences=orders, number_of_positions=4
    ).sum() == pytest.approx(1.0)


def test_the_circuit_of_the_chain_gives_an_order_never_seen_no_probability(
    courses_template,
):
    assert list(
        chain_probabilities(
            courses_template,
            sequences=[[Dessert, MainCourse], []],
            number_of_positions=4,
        )
    ) == [0.0, 0.0]


def test_the_circuit_of_the_chain_holds_as_many_parts_as_positions(
    courses_template,
):
    orders_of_two_parts_at_most = [
        [MainCourse],
        [Starter, MainCourse],
        [MainCourse, Dessert],
    ]
    every_order = chain_probabilities(
        courses_template,
        sequences=[*orders_of_two_parts_at_most, [Starter, MainCourse, Dessert]],
        number_of_positions=4,
    )
    two_positions = chain_probabilities(
        courses_template, sequences=orders_of_two_parts_at_most, number_of_positions=2
    )
    assert two_positions == pytest.approx(every_order[:3] / every_order[:3].sum())


# %% the successions of part classes


def test_the_class_circuit_counts_the_successions_of_an_ordered_relation(
    menu_circuit, courses_template
):
    names = {
        variable.name for variable in menu_circuit.class_probabilistic_circuit.variables
    }
    relation = courses_template.relation
    assert len(relation.transition_count_names) == len(relation.part_classes) ** 2
    assert set(relation.transition_count_names) <= names


def test_an_unordered_relation_counts_no_successions(plate_circuit):
    relation = plate_circuit.exchangeable_distribution_templates["garnishes"].relation
    assert relation.transition_count_names == []


def test_a_succession_count_counts_how_often_one_class_follows_another(
    courses_template, kitchen
):
    relation = courses_template.relation
    menu = kitchen.menu(
        serves_starter=True,
        serves_dessert=True,
        generator=np.random.default_rng(0),
    )
    counts = relation.transition_counts_in(instance=menu)
    followed = {name for name, count in counts.items() if count == 1}
    assert followed == {
        relation.transition_count_name(
            predecessor_class=Starter, successor_class=MainCourse
        ),
        relation.transition_count_name(
            predecessor_class=MainCourse, successor_class=Dessert
        ),
    }
    assert set(counts.values()) == {0, 1}


# %% grounding


def test_an_ordered_relation_grounds_a_template_per_part(menu_circuit):
    query = a(Menu)(
        price=...,
        courses=[
            a(Starter)(calories=...),
            a(MainCourse)(calories=..., portion=...),
        ],
    )
    query.resolve()
    np.random.seed(0)
    grounded = menu_circuit.ground(query)
    names = {variable.name for variable in grounded.variables}
    assert grounded.is_valid()
    assert {
        "Menu.courses[0].calories",
        "Menu.courses[1].calories",
        "Menu.courses[1].portion",
    } <= names


def test_grounding_conditions_on_the_successions_of_the_query(menu_circuit):
    relation = menu_circuit.exchangeable_distribution_templates["courses"].relation
    query = a(Menu)(
        price=...,
        courses=[a(Starter)(calories=...), a(MainCourse)(calories=..., portion=...)],
    )
    query.resolve()
    np.random.seed(0)
    grounded = menu_circuit.ground(query)
    variable_of_name = {variable.name: variable for variable in grounded.variables}
    succession = variable_of_name[
        relation.transition_count_name(
            predecessor_class=Starter, successor_class=MainCourse
        )
    ]
    samples = grounded.marginal([succession]).sample(50)
    assert set(samples[:, 0]) == {1}


def test_a_nested_ordered_relation_grounds_with_its_successions(kitchen):
    circuit = RelationalProbabilisticCircuit().fit(
        instances=kitchen.restaurants(count=30, seed=0)
    )
    courses_relation = (
        circuit.exchangeable_distribution_templates["menus"]
        .template_of_part_class(part_class=Menu)
        .exchangeable_distribution_templates["courses"]
        .relation
    )
    query = a(Restaurant)(
        seats=...,
        menus=[
            a(Menu)(
                price=...,
                courses=[
                    a(Starter)(calories=...),
                    a(MainCourse)(calories=..., portion=...),
                ],
            )
        ],
    )
    query.resolve()
    np.random.seed(0)
    grounded = circuit.ground(query)
    names = {variable.name for variable in grounded.variables}
    assert grounded.is_valid()
    assert {
        f"Restaurant.menus[0].{name}"
        for name in courses_relation.transition_count_names
    } <= names


# %% serialization and storage


def test_a_deserialized_circuit_keeps_the_chain(courses_template, menu_circuit):
    restored = from_json(json.loads(json.dumps(to_json(menu_circuit))))
    assert (
        restored.exchangeable_distribution_templates["courses"].part_class_chain
        == courses_template.part_class_chain
    )


def test_a_stored_circuit_loads_back_with_the_chain(
    menu_circuit, courses_template, session, database
):
    from krrood.probabilistic_models.orm.ormatic_interface import (
        RelationalProbabilisticCircuitDAO,
    )

    session.add(to_dao(menu_circuit))
    session.commit()
    session.expire_all()
    loaded = (
        session.scalars(
            select(RelationalProbabilisticCircuitDAO).where(
                RelationalProbabilisticCircuitDAO.class_ == Menu
            )
        )
        .one()
        .from_dao()
    )
    assert (
        loaded.exchangeable_distribution_templates["courses"].part_class_chain
        == courses_template.part_class_chain
    )
