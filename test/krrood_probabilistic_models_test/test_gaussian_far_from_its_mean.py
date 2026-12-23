"""
Tests of Gaussians far above their mean, where the cumulative probability rounds to one.

A Gaussian centered at zero gives an interval and its mirror image the same probability,
and the mirror image lies below the mean, where nothing rounds to one.
"""

from __future__ import annotations

import numpy as np
import pytest
from krrood.random_events.interval import closed, SimpleInterval
from krrood.random_events.product_algebra import SimpleEvent
from krrood.random_events.variable import Continuous

from krrood.probabilistic_models.adapters.rustworkx_tensorized.rustworkx_to_tensorized import (
    RustworkxCircuitToLayeredCircuitConverter,
)
from krrood.probabilistic_models.distributions.gaussian import (
    GaussianDistribution,
    TruncatedGaussianDistribution,
)
from krrood.probabilistic_models.probabilistic_circuit.probabilistic_circuit_representation import (
    ProbabilisticCircuitRepresentation,
)
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit,
    leaf,
)

# %% intervals


def simple_interval(lower: float, upper: float) -> SimpleInterval:
    """
    :param lower: The lower bound.
    :param upper: The upper bound.
    :return: The closed interval between the bounds.
    """
    return closed(lower, upper).simple_sets[0]


# %% fixtures


@pytest.fixture(params=["whole line", "truncated to the middle"])
def symmetric_gaussian(request, x: Continuous) -> GaussianDistribution:
    """
    A Gaussian that is symmetric around zero, on the whole line or between -20 and 20.
    """
    if request.param == "whole line":
        return GaussianDistribution(variable=x, location=0.0, scale=1.0)
    return TruncatedGaussianDistribution(
        variable=x, location=0.0, scale=1.0, interval=simple_interval(-20.0, 20.0)
    )


@pytest.fixture(params=["rustworkx", "layered"])
def circuit(
    request, symmetric_gaussian: GaussianDistribution
) -> ProbabilisticCircuitRepresentation:
    """
    The Gaussian as a circuit of one leaf, in both representations.
    """
    circuit = ProbabilisticCircuit()
    leaf(symmetric_gaussian, circuit)
    if request.param == "rustworkx":
        return circuit
    return RustworkxCircuitToLayeredCircuitConverter.convert(data=circuit)


# %% tests


def test_an_interval_is_as_likely_as_its_mirror_image(circuit, x):
    above = SimpleEvent.from_data({x: closed(9, 10)}).as_composite_set()
    below = SimpleEvent.from_data({x: closed(-10, -9)}).as_composite_set()

    probability = circuit.probability(event=above)

    assert probability > 0
    assert probability == pytest.approx(circuit.probability(event=below), abs=0)


def test_a_truncation_mirrors_the_truncation_to_the_mirror_image(circuit, x):
    above = circuit.log_truncated(
        event=SimpleEvent.from_data({x: closed(9, 10)}).as_composite_set()
    )
    below = circuit.log_truncated(
        event=SimpleEvent.from_data({x: closed(-10, -9)}).as_composite_set()
    )

    assert above.log_probability == pytest.approx(below.log_probability)
    values = np.array([[9.0], [9.25], [9.5], [10.0]])
    assert above.distribution.log_likelihood(events=values) == pytest.approx(
        below.distribution.log_likelihood(events=-values)
    )
    assert above.distribution.cumulative_distribution_function(
        events=values
    ) == pytest.approx(
        1 - below.distribution.cumulative_distribution_function(events=-values)
    )
