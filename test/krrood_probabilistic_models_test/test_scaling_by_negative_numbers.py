"""
Tests of scaling the continuous distributions over one variable, and the layers of them,
by a negative number, which mirrors them at zero.
"""

from __future__ import annotations

import numpy as np
import pytest
from krrood.random_events.interval import Bound, SimpleInterval
from krrood.random_events.variable import Continuous

from krrood.probabilistic_models.adapters.rustworkx_tensorized.rustworkx_to_tensorized import (
    RustworkxCircuitToLayeredCircuitConverter,
)
from krrood.probabilistic_models.distributions.distributions import (
    ContinuousDistribution,
)
from krrood.probabilistic_models.distributions.gaussian import (
    GaussianDistribution,
    TruncatedGaussianDistribution,
)
from krrood.probabilistic_models.distributions.linear_density import (
    LinearDensityDistribution,
)
from krrood.probabilistic_models.distributions.uniform import UniformDistribution
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit,
    leaf,
)

# %% fixtures


@pytest.fixture
def half_open_interval() -> SimpleInterval:
    """
    The interval [1, 3), whose bounds are of a different kind.
    """
    return SimpleInterval.from_data(
        lower=1.0, upper=3.0, left=Bound.CLOSED, right=Bound.OPEN
    )


@pytest.fixture(params=["gaussian", "truncated gaussian", "uniform", "linear density"])
def distribution(
    request, x: Continuous, half_open_interval: SimpleInterval
) -> ContinuousDistribution:
    """
    One distribution of every kind, none of them symmetric around zero.
    """
    match request.param:
        case "gaussian":
            return GaussianDistribution(variable=x, location=2.0, scale=0.5)
        case "truncated gaussian":
            return TruncatedGaussianDistribution(
                variable=x, interval=half_open_interval, location=2.5, scale=0.5
            )
        case "uniform":
            return UniformDistribution(variable=x, interval=half_open_interval)
        case "linear density":
            return LinearDensityDistribution(
                variable=x,
                interval=half_open_interval,
                anchor=1.0,
                height=0.25,
                slope=0.5,
            )


@pytest.fixture
def points() -> np.ndarray:
    """
    Points around, inside and exactly at the bounds of the half-open interval.
    """
    return np.array([[0.5], [1.0], [1.5], [2.0], [2.5], [3.0], [3.5]])


# %% tests


def test_a_mirrored_distribution_gives_mirrored_points_their_density(
    distribution, points, x
):
    expected = distribution.likelihood(events=points) / 2
    distribution.apply_scaling(scaling={x: -2.0})
    np.testing.assert_allclose(distribution.likelihood(events=-2 * points), expected)


def test_a_mirrored_distribution_has_its_expectation_at_the_mirrored_place(
    distribution, x
):
    expected = -2 * distribution.expectation(variables=[x])[x]
    distribution.apply_scaling(scaling={x: -2.0})
    assert distribution.expectation(variables=[x])[x] == pytest.approx(expected)


def test_a_mirrored_layer_gives_mirrored_points_their_density(distribution, points, x):
    expected = distribution.likelihood(events=points) / 2
    circuit = ProbabilisticCircuit()
    leaf(distribution, circuit)
    layered = RustworkxCircuitToLayeredCircuitConverter.convert(data=circuit)
    layered.apply_scaling(scaling={x: -2.0})
    np.testing.assert_allclose(
        np.exp(layered.log_likelihood(events=-2 * points)), expected, atol=1e-12
    )
