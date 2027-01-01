"""
A circuit converts into any representation that a chain of converters of whole circuits
reaches.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest
from krrood.random_events.interval import closed
from krrood.random_events.product_algebra import SimpleEvent
from krrood.random_events.variable import Continuous
from sortedcontainers import SortedSet

from krrood.probabilistic_models.adapters.circuit_representations import (
    CircuitRepresentations,
)
from krrood.probabilistic_models.adapters.exceptions import NoConversionPathError
from krrood.probabilistic_models.adapters.rustworkx_tensorized.rustworkx_to_tensorized import (
    RustworkxCircuitToLayeredCircuitConverter,
)
from krrood.probabilistic_models.adapters.rustworkx_tensorized.tensorized_to_rustworkx import (
    LayeredCircuitToRustworkxCircuitConverter,
)
from krrood.probabilistic_models.distributions.gaussian import GaussianDistribution
from krrood.probabilistic_models.learning.structure.region_graph.region_graph import (
    RegionGraph,
)
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit as RustworkxProbabilisticCircuit,
    ProductUnit,
    SumUnit,
    leaf,
)
from krrood.probabilistic_models.probabilistic_circuit.tensorized.inner_layer.sum_layer import (
    SumLayer,
)
from krrood.probabilistic_models.probabilistic_circuit.tensorized.layered_probabilistic_circuit import (
    LayeredProbabilisticCircuit,
)

from ..circuit_building import uniform_layer_of


@dataclass(kw_only=True)
class SubclassOfARepresentation(RustworkxProbabilisticCircuit):
    """
    A circuit type derived from a representation, as a learned circuit is.
    """


# %% fixtures


@pytest.fixture
def representations() -> CircuitRepresentations:
    """
    Every representation of circuits and the converters between them.
    """
    return CircuitRepresentations()


@pytest.fixture
def rustworkx_mixture_of_products(x, y) -> RustworkxProbabilisticCircuit:
    """
    A rustworkx circuit over *x* and *y* that mixes two products of Gaussians.
    """
    circuit = RustworkxProbabilisticCircuit()
    root = SumUnit(probabilistic_circuit=circuit)
    for weight, location in [(0.3, -1.0), (0.7, 2.0)]:
        product = ProductUnit(probabilistic_circuit=circuit)
        for variable in [x, y]:
            product.add_subcircuit(
                subcircuit=leaf(
                    GaussianDistribution(
                        variable=variable, location=location, scale=1.0
                    ),
                    circuit,
                )
            )
        root.add_subcircuit(subcircuit=product, log_weight=np.log(weight))
    return circuit


# %% paths between representations


def test_rustworkx_reaches_layered_in_one_step(representations):
    assert representations.converters_between(
        circuit_type=RustworkxProbabilisticCircuit,
        representation=LayeredProbabilisticCircuit,
    ) == [RustworkxCircuitToLayeredCircuitConverter]


def test_layered_reaches_rustworkx_in_one_step(representations):
    assert representations.converters_between(
        circuit_type=LayeredProbabilisticCircuit,
        representation=RustworkxProbabilisticCircuit,
    ) == [LayeredCircuitToRustworkxCircuitConverter]


def test_subclass_of_a_representation_converts_like_it(representations):
    assert representations.converters_between(
        circuit_type=SubclassOfARepresentation,
        representation=LayeredProbabilisticCircuit,
    ) == [RustworkxCircuitToLayeredCircuitConverter]


def test_unreachable_representation_is_refused(
    representations, rustworkx_mixture_of_products
):
    with pytest.raises(NoConversionPathError):
        representations.convert(
            circuit=rustworkx_mixture_of_products, representation=SortedSet
        )


# %% conversions


def test_rustworkx_circuit_converts_into_the_same_layered_distribution(
    representations, rustworkx_mixture_of_products
):
    """
    A rustworkx circuit converted into a layered circuit has its likelihood.
    """
    layered = representations.convert(
        circuit=rustworkx_mixture_of_products,
        representation=LayeredProbabilisticCircuit,
    )
    assert isinstance(layered, LayeredProbabilisticCircuit)
    events = np.random.normal(size=(20, 2))
    np.testing.assert_allclose(
        layered.log_likelihood(events=events),
        rustworkx_mixture_of_products.log_likelihood(events=events),
        rtol=1e-12,
    )


def test_region_graph_circuit_converts_into_the_same_rustworkx_distribution(
    representations,
):
    """
    A layered circuit of a region graph converted into a rustworkx circuit has its
    likelihood.
    """
    variables = SortedSet(Continuous(name=name) for name in "wxyz")
    layered = (
        RegionGraph(variables=variables, partitions=2, depth=1, repetitions=2)
        .create_random_region_graph()
        .to_probabilistic_circuit()
        .to_namespace(namespace=np)
    )
    rustworkx = representations.convert(
        circuit=layered, representation=RustworkxProbabilisticCircuit
    )
    assert isinstance(rustworkx, RustworkxProbabilisticCircuit)
    events = np.random.normal(size=(20, 4))
    np.testing.assert_allclose(
        rustworkx.log_likelihood(events=events),
        layered.log_likelihood(events=events),
        rtol=1e-9,
    )


def test_child_layer_mixed_twice_keeps_both_weights_in_rustworkx(representations, x):
    """
    A layered mixture that lists one child layer twice gives it the sum of both weights.
    """
    repeated, other = [
        uniform_layer_of(0, [interval]) for interval in [(0.0, 1.0), (2.0, 3.0)]
    ]
    layered = LayeredProbabilisticCircuit(
        root=SumLayer.mixture_of(
            child_layers=[repeated, repeated, other],
            log_weights=np.log([0.5, 0.25, 0.25]),
        ),
        variables=SortedSet([x]),
    )
    event = SimpleEvent.from_data({x: closed(0, 1)}).as_composite_set()

    rustworkx = representations.convert(
        circuit=layered, representation=RustworkxProbabilisticCircuit
    )

    assert layered.probability(event=event) == pytest.approx(0.75)
    assert rustworkx.probability(event=event) == pytest.approx(0.75)


def test_circuit_in_the_requested_representation_is_returned_as_it_is(
    representations, rustworkx_mixture_of_products
):
    assert (
        representations.convert(
            circuit=rustworkx_mixture_of_products,
            representation=RustworkxProbabilisticCircuit,
        )
        is rustworkx_mixture_of_products
    )
