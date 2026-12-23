"""
Tests of patterns that assign an attribute a variable over booleans or over the members
of an enum, sampled from a probabilistic model.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.factories import a, variable
from krrood.entity_query_language.query.match import Match
from krrood.parametrization.model_registries import FullyFactorizedRegistry
from krrood.parametrization.parameterizer import UnderspecifiedParameters
from krrood.parametrization.probabilistic_backend import ProbabilisticBackend
from krrood.parametrization.sampled_variable import SampledVariable
from krrood.random_events.set import Set
from krrood.random_events.variable import Symbolic

from ..dataset.example_classes import GraspAttempt
from ..dataset.unstated_fields import Colour, Lamp
from ..dataset.values_told_apart_by_equality import (
    GridCell,
    Rotation,
    TurnOnTheSpot,
)

# %% patterns


def grasp_attempt_over(outcomes: list[bool]) -> Match[GraspAttempt]:
    """
    :param outcomes: The outcomes the attempt may have.
    :return: A pattern of an attempt that has one of them.
    """
    return a(GraspAttempt)(arm=..., grasped=variable(bool, outcomes))


def lamp_over(colours: list[Colour]) -> Match[Lamp]:
    """
    :param colours: The colours the lamp may have.
    :return: A pattern of a lamp that has one of them.
    """
    return a(Lamp)(brightness=..., colour=variable(Colour, colours))


def turn_over(rotations: list[Rotation]) -> Match[TurnOnTheSpot]:
    """
    :param rotations: The rotations the turn may have.
    :return: A pattern of a turn that has one of them.
    """
    return a(TurnOnTheSpot)(duration=..., rotation=variable(Rotation, rotations))


# %% tests


@pytest.mark.parametrize("outcomes", [[True], [False], [True, False]])
def test_samples_hold_the_booleans_a_variable_ranges_over(outcomes):
    backend = ProbabilisticBackend(
        model_registry=FullyFactorizedRegistry(), number_of_samples=50
    )
    attempts = list(grasp_attempt_over(outcomes).evaluate(backend=backend))
    assert len(attempts) == 50
    assert {attempt.grasped for attempt in attempts} == set(outcomes)


@pytest.mark.parametrize("colours", [[Colour.RED], [Colour.GREEN], list(Colour)])
def test_samples_hold_the_enum_members_a_variable_ranges_over(colours):
    backend = ProbabilisticBackend(
        model_registry=FullyFactorizedRegistry(), number_of_samples=50
    )
    lamps = list(lamp_over(colours).evaluate(backend=backend))
    assert len(lamps) == 50
    assert {lamp.colour for lamp in lamps} == set(colours)


@pytest.mark.parametrize("rotations", [[Rotation.RIGHT], list(Rotation)])
def test_samples_tell_enum_members_of_the_same_hash_apart(rotations):
    assert hash(Rotation.RIGHT) == hash(Rotation.BACK)
    backend = ProbabilisticBackend(
        model_registry=FullyFactorizedRegistry(), number_of_samples=50
    )
    turns = list(turn_over(rotations).evaluate(backend=backend))
    assert len(turns) == 50
    assert {turn.rotation for turn in turns} == set(rotations)


@pytest.mark.parametrize(
    "pattern",
    [
        grasp_attempt_over([False]),
        lamp_over([Colour.GREEN]),
        turn_over([Rotation.RIGHT]),
    ],
)
def test_the_bindings_of_a_sample_give_the_sample_back(pattern):
    parameters = UnderspecifiedParameters(statement=pattern)
    model = parameters.resolve_conditioned_and_truncated_model(
        model=FullyFactorizedRegistry().get_model(parameters=parameters)
    )
    sample = model.sample(amount=1)
    [bindings] = parameters.bindings_from_model_samples(
        variables=model.variables, samples=sample
    )
    assert (
        parameters.model_sample_from_bindings(
            variables=model.variables, bindings=bindings
        ).tolist()
        == sample.tolist()
    )


def test_a_hashed_object_is_not_compared_with_the_hashes():
    cells = [GridCell(row=0, column=0), GridCell(row=1, column=2)]
    cell_variable = Symbolic(
        name="cell",
        domain=Set.from_iterable(iterable=[hash(cell) for cell in cells]),
    )
    sampled_variable = SampledVariable(variable=cell_variable)
    assert [
        sampled_variable.domain_object_to_sample(domain_object=cell) for cell in cells
    ] == [cell_variable.domain.element_indices[hash(cell)] for cell in cells]
