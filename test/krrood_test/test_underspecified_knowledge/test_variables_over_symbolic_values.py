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

from ..dataset.example_classes import GraspAttempt
from ..dataset.unstated_fields import Colour, Lamp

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


@pytest.mark.parametrize(
    "pattern", [grasp_attempt_over([False]), lamp_over([Colour.GREEN])]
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
