"""
The same conditions asked of a probability model and of a space of possible answers.
"""

from __future__ import annotations

from dataclasses import dataclass

from krrood.entity_query_language.backends import EntityQueryLanguageGenerativeBackend
from krrood.entity_query_language.factories import (
    a,
    and_,
    average,
    entity,
    exists,
    max as largest,
    or_,
    probability_of,
    variable,
)
from krrood.parametrization.model_registries import DictRegistry, UniformPriorRegistry
from krrood.parametrization.probabilistic_backend import ProbabilisticBackend
from krrood.probabilistic_models.distributions.uniform import UniformDistribution
from krrood.probabilistic_models.probabilistic_circuit.rx.probabilistic_circuit import (
    ProbabilisticCircuit,
    ProductUnit,
    leaf,
)
from krrood.random_events.interval import closed
from krrood.random_events.variable import Continuous

from programs.asked_of_a_database import is_hot
from showing import Shown
from workshop import Machine, Part, make_workshop

# %% a model that is worked out by hand


def _model() -> ProbabilisticBackend:
    """
    :return: Parts whose temperature is anywhere between 0 and 100, whose weight between
        0 and 10 and whose machine's limit between 0 and 100, all equally likely and
        without influence on each other.
    """
    circuit = ProbabilisticCircuit()
    root = ProductUnit(probabilistic_circuit=circuit)
    for name, highest in (
        ("Part.temperature", 100),
        ("Part.weight", 10),
        ("Part.made_by.limit", 100),
    ):
        root.add_subcircuit(
            subcircuit=leaf(
                UniformDistribution(
                    variable=Continuous(name=name),
                    interval=closed(0, highest).simple_sets[0],
                ),
                circuit,
            )
        )
    return ProbabilisticBackend(model_registry=DictRegistry(models={Part: circuit}))


# %% how likely a condition is


def probability_of_a_comparison() -> Shown:
    """
    How likely a part is hotter than 70.
    """
    part = variable(Part)
    answer = probability_of(part.temperature > 70).first(backend=_model())
    return Shown(should_be=0.3, came_out=round(float(answer), 6))


def probability_of_and_or() -> Shown:
    """
    How likely a part is hot and light, or very cold.
    """
    part = variable(Part)
    answer = probability_of(
        or_(and_(part.temperature > 70, part.weight < 5), part.temperature < 10)
    ).first(backend=_model())
    return Shown(should_be=0.25, came_out=round(float(answer), 6))


def probability_when_something_is_known() -> Shown:
    """
    How likely a part is above 90, once it is known to be above 80.
    """
    part = variable(Part)
    answer = probability_of(part.temperature > 90, part.temperature > 80).first(
        backend=_model()
    )
    return Shown(should_be=0.5, came_out=round(float(answer), 6))


def average_under_the_model() -> Shown:
    """
    The average temperature.
    """
    part = variable(Part)
    return Shown(
        should_be=50.0,
        came_out=round(float(average(part.temperature).first(backend=_model())), 6),
    )


def average_under_a_condition() -> Shown:
    """
    The average temperature of parts above 80.
    """
    part = variable(Part)
    query = a(entity(average(part.temperature)).where(part.temperature > 80))
    return Shown(should_be=90.0, came_out=round(query.first(backend=_model()), 6))


def two_values_compared_with_each_other() -> Shown:
    """
    How likely a part is hotter than its machine's limit: one half.
    """
    part = variable(Part)
    answer = probability_of(part.temperature > part.made_by.limit).first(
        backend=_model()
    )
    return Shown(should_be=0.5, came_out=round(float(answer), 6))


def two_things_of_one_kind() -> Shown:
    """
    How likely one part is above 70 and another part below 30.
    """
    hot, cold = variable(Part), variable(Part)
    answer = probability_of(and_(hot.temperature > 70, cold.temperature < 30)).first(
        backend=_model()
    )
    return Shown(should_be=0.09, came_out=round(float(answer), 6))


def sum_in_a_condition() -> Shown:
    """
    How likely temperature plus ten is above 70.
    """
    part = variable(Part)
    answer = probability_of(part.temperature + 10 > 70).first(backend=_model())
    return Shown(should_be=0.4, came_out=round(float(answer), 6))


def there_is_one() -> Shown:
    """
    How likely a machine made some hot part.
    """
    machine = variable(Machine)
    part = variable(Part)
    answer = probability_of(
        exists(part, and_(part.made_by == machine, part.temperature > 70))
    ).first(backend=_model())
    return Shown(should_be="a number between 0 and 1", came_out=answer)


def highest_value() -> Shown:
    """
    The highest temperature the model allows.
    """
    part = variable(Part)
    return Shown(
        should_be=100.0, came_out=largest(part.temperature).first(backend=_model())
    )


def python_function() -> Shown:
    """
    How likely a part is hot, where a Python function says what hot is.
    """
    part = variable(Part)
    answer = probability_of(is_hot(part=part)).first(backend=_model())
    return Shown(should_be=0.3, came_out=answer)


# %% making examples


@dataclass(kw_only=True)
class OvenSetting:
    """
    What an oven is set to: numbers only.
    """

    temperature: float
    """
    How hot.
    """

    minutes: float
    """
    How long.
    """


def draw_examples_of_a_condition() -> Shown:
    """
    Two hundred invented settings, each in one of the two allowed ranges.
    """
    setting = a(OvenSetting)
    setting.where(
        or_(
            and_(setting.temperature >= 10.0, setting.temperature <= 20.0),
            and_(setting.temperature >= 50.0, setting.temperature <= 60.0),
        ),
        setting.minutes >= 1.0,
        setting.minutes <= 2.0,
    )
    drawn = list(
        setting.evaluate(
            backend=ProbabilisticBackend(
                model_registry=UniformPriorRegistry(), number_of_samples=200
            )
        )
    )
    return Shown(
        should_be=(200, True, True),
        came_out=(
            len(drawn),
            all(
                10 <= one.temperature <= 20 or 50 <= one.temperature <= 60
                for one in drawn
            ),
            any(one.temperature <= 20 for one in drawn)
            and any(one.temperature >= 50 for one in drawn),
        ),
    )


def draw_examples_of_a_thing_with_a_name() -> Shown:
    """
    Five invented machines called "new", between one and five years old.
    """
    machine = a(Machine)(name="new", limit=60.0)
    machine.where(machine.age >= 1, machine.age <= 5)
    drawn = list(
        machine.evaluate(
            backend=ProbabilisticBackend(
                model_registry=UniformPriorRegistry(), number_of_samples=5
            )
        )
    )
    return Shown(
        should_be=(5, True),
        came_out=(len(drawn), all(1 <= one.age <= 5 for one in drawn)),
    )


def field_named_like_a_method_of_the_query() -> Shown:
    """
    A field called limit, read from a described machine: the query has a method of that
    name, which hides it.
    """
    described = a(Machine).from_(domain=make_workshop(parts=0)[0])
    direct = variable(Machine)
    return Shown(
        should_be="both compare",
        came_out=(
            "both compare"
            if not callable(vars(type(described)).get("limit"))
            else f"{type(direct.limit).__name__} but {type(described.limit).__name__}"
        ),
    )


def all_combinations_of_listed_values() -> Shown:
    """
    Every machine that can be made from two names and three ages with age above 1.
    """
    age = variable(int, [1, 2, 3])
    name = variable(str, ["left", "right"])
    machine = a(Machine)(name=name, age=age, limit=60.0)
    machine.where(machine.age > 1)
    made = list(machine.evaluate(backend=EntityQueryLanguageGenerativeBackend()))
    return Shown(
        should_be=[("left", 2), ("left", 3), ("right", 2), ("right", 3)],
        came_out=sorted((one.name, one.age) for one in made),
    )
