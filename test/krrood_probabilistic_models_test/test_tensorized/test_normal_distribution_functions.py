"""
Tests of the normal distribution functions of every supported array backend.
"""

from types import ModuleType

import jax
import jax.numpy as jnp
import numpy as np
import pytest
from scipy.stats import norm

from krrood.probabilistic_models.probabilistic_circuit.tensorized import (
    normal_distribution_functions,
)
from krrood.probabilistic_models.probabilistic_circuit.tensorized.exceptions import (
    UnsupportedArrayBackendError,
)
from krrood.probabilistic_models.probabilistic_circuit.tensorized.normal_distribution_functions import (
    JaxNormalDistributionFunctions,
    ScipyNormalDistributionFunctions,
    NormalDistributionFunctions,
)

# %% fixtures


@pytest.fixture
def values() -> np.ndarray:
    """
    A column of values, with both infinities among them.
    """
    return np.array([[-np.inf], [-3.0], [-0.5], [0.0], [1.25], [40.0], [np.inf]])


@pytest.fixture
def location() -> np.ndarray:
    """
    The means of three normal distributions.
    """
    return np.array([-1.0, 0.0, 2.5])


@pytest.fixture
def scale() -> np.ndarray:
    """
    The standard deviations of three normal distributions.
    """
    return np.array([0.5, 1.0, 3.0])


@pytest.fixture
def float64_jax():
    """
    Let jax compute in double precision for the duration of a test.
    """
    with jax.enable_x64(True):
        yield


# %% the backend is chosen by the arrays


def test_numpy_arrays_get_the_scipy_functions(location):
    """
    Numpy parameters select the functions scipy computes.
    """
    assert isinstance(
        NormalDistributionFunctions.from_arrays(location),
        ScipyNormalDistributionFunctions,
    )


def test_jax_arrays_get_the_jax_functions(location):
    """
    Jax parameters select the functions jax computes.
    """
    assert isinstance(
        NormalDistributionFunctions.from_arrays(jnp.asarray(location)),
        JaxNormalDistributionFunctions,
    )


def test_arrays_of_an_unsupported_backend_raise(monkeypatch, location):
    """
    Arrays of a backend no subclass supports raise instead of falling back.
    """
    monkeypatch.setattr(
        normal_distribution_functions,
        normal_distribution_functions.array_namespace.__name__,
        lambda *arrays: ModuleType("unsupported"),
    )
    with pytest.raises(UnsupportedArrayBackendError):
        NormalDistributionFunctions.from_arrays(location)


# %% numpy


def test_numpy_log_density_is_that_of_scipy(values, location, scale):
    """
    On numpy the log-density equals that of :data:`scipy.stats.norm` bit for bit.
    """
    np.testing.assert_array_equal(
        NormalDistributionFunctions.from_arrays(location).log_density(
            values=values, location=location, scale=scale
        ),
        norm.logpdf(values, loc=location, scale=scale),
    )


def test_numpy_cumulative_distribution_is_that_of_scipy(values, location, scale):
    """
    On numpy the distribution function equals that of :data:`scipy.stats.norm` bit for
    bit.
    """
    np.testing.assert_array_equal(
        NormalDistributionFunctions.from_arrays(location).cumulative_distribution(
            values=values, location=location, scale=scale
        ),
        norm.cdf(values, loc=location, scale=scale),
    )


# %% jax


def test_jax_log_density_is_that_of_scipy(float64_jax, values, location, scale):
    """
    On jax, compiled, the log-density agrees with that of :data:`scipy.stats.norm`.
    """
    jax_location, jax_scale = jnp.asarray(location), jnp.asarray(scale)
    result = jax.jit(NormalDistributionFunctions.from_arrays(jax_location).log_density)(
        values=jnp.asarray(values), location=jax_location, scale=jax_scale
    )
    np.testing.assert_allclose(
        np.asarray(result), norm.logpdf(values, loc=location, scale=scale)
    )


def test_jax_cumulative_distribution_is_that_of_scipy(
    float64_jax, values, location, scale
):
    """
    On jax, compiled, the distribution function agrees with that of
    :data:`scipy.stats.norm`.
    """
    jax_location, jax_scale = jnp.asarray(location), jnp.asarray(scale)
    result = jax.jit(
        NormalDistributionFunctions.from_arrays(jax_location).cumulative_distribution
    )(values=jnp.asarray(values), location=jax_location, scale=jax_scale)
    np.testing.assert_allclose(
        np.asarray(result), norm.cdf(values, loc=location, scale=scale)
    )


# %% every backend, far from the mean


def test_cumulative_distribution_is_precise_far_below_the_mean(array_backend):
    """
    Every backend tells small probabilities apart from zero.
    """
    values = np.array([-30.0, -9.0, -6.0])
    result = NormalDistributionFunctions.from_arrays(
        array_backend.asarray(values)
    ).standard_cumulative_distribution(values=array_backend.asarray(values))
    np.testing.assert_allclose(np.asarray(result), norm.cdf(values), rtol=1e-11)


def test_probability_between_is_precise_on_both_sides_of_the_mean(array_backend):
    """
    Every backend gives an interval far above the mean the probability of its mirror
    image below the mean.
    """
    lower, upper = np.array([-10.0, 9.0, -1.0]), np.array([-9.0, 10.0, 2.0])
    mean, standard_deviation = array_backend.asarray(0.0), array_backend.asarray(1.0)
    result = NormalDistributionFunctions.from_arrays(mean).probability_between(
        lower=array_backend.asarray(lower),
        upper=array_backend.asarray(upper),
        location=mean,
        scale=standard_deviation,
    )
    tail = norm.cdf(-9.0) - norm.cdf(-10.0)
    np.testing.assert_allclose(
        np.asarray(result), [tail, tail, norm.cdf(2.0) - norm.cdf(-1.0)], rtol=1e-11
    )


def test_probability_between_keeps_the_floating_point_type(array_backend):
    """
    Single precision bounds and parameters give a single precision probability.
    """
    lower, upper, location, scale = (
        array_backend.asarray([value], dtype=array_backend.float32)
        for value in (1.0, 2.0, 0.0, 1.0)
    )
    result = NormalDistributionFunctions.from_arrays(location).probability_between(
        lower=lower, upper=upper, location=location, scale=scale
    )
    assert result.dtype == array_backend.float32
