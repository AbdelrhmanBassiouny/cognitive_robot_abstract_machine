"""
Campaigns that try the structure of a trial, which kinds of step it takes in which
order, before the parameters of the trial and of its steps.
"""

from __future__ import annotations

import dataclasses
import inspect
import itertools
from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass

import numpy as np
from typing_extensions import Generic

from krrood.entity_query_language.factories import ConditionType, a
from krrood.entity_query_language.query.match import Match
from krrood.parametrization.model_registries import (
    ModelRegistry,
    RelationalCircuitRegistry,
    UniformPriorRegistry,
)
from krrood.parametrization.probabilistic_backend import ProbabilisticBackend
from krrood.parametrization.trials.models import TrialModel
from krrood.parametrization.trials.parameter_spaces import (
    ParameterSource,
    ParameterSpace,
)
from krrood.parametrization.trials.records import ParametersTypeVar
from krrood.parametrization.trials.steps import (
    ParametersWithStepsTypeVar,
    StepTypeVar,
    TrialWithSteps,
)
from krrood.patterns.classproperty import classproperty
from krrood.patterns.subclass_safe_generic import (
    DerivedGenericParameter,
    SubClassSafeGeneric,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.open_structure_limits import (
    OpenStructureLimits,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.structure_distribution import (
    StructureDistribution,
)

# %% the structures and parameters a campaign may try


@dataclass(kw_only=True)
class StructureSpace(Generic[ParametersWithStepsTypeVar], SubClassSafeGeneric, ABC):
    """
    The trials with steps a campaign may try: the parameters of a parameter space, any
    sequence of :attr:`minimum_number_of_steps` to :attr:`maximum_number_of_steps` steps
    of the concrete step classes, and the values the parameters of each step may take.

    A subclass binds what the trials are tried with.
    """

    parameter_space: ParameterSpace[ParametersTypeVar]
    """
    The values the parameters of the trial may take.
    """

    minimum_number_of_steps: int = 1
    """
    The fewest steps a trial takes.
    """

    maximum_number_of_steps: int = 3
    """
    The most steps a trial takes.
    """

    @classproperty
    def derived_generic_parameters(cls) -> tuple[DerivedGenericParameter, ...]:
        """
        The parameters of the trial and the step class, read from what the trials are
        tried with.
        """
        return (
            DerivedGenericParameter(
                parameter=ParametersTypeVar, source=ParametersWithStepsTypeVar
            ),
            DerivedGenericParameter(
                parameter=StepTypeVar, source=ParametersWithStepsTypeVar
            ),
        )

    @property
    def parameters_with_steps_type(self) -> type[ParametersWithStepsTypeVar]:
        """
        What the trials are tried with, as the subclass binds it.
        """
        return self.get_type_of_generic_parameter(parameter=ParametersWithStepsTypeVar)

    @abstractmethod
    def step_conditions(self, *, step: Match[StepTypeVar]) -> list[ConditionType]:
        """
        :param step: The pattern of one step of one concrete kind, to reach every
            parameter of the step from.
        :return: The conditions the parameters of the step meet, such as the bounds of
            each.
        """

    @property
    def step_classes(self) -> list[type[StepTypeVar]]:
        """
        The concrete kinds of step: every subclass of the step class that neither has
        abstract methods nor derives from :class:`~abc.ABC` directly, by name.
        """
        step_class = self.get_type_of_generic_parameter(parameter=StepTypeVar)
        subclasses = []
        unvisited = [step_class]
        while unvisited:
            visited = unvisited.pop()
            subclasses.append(visited)
            unvisited.extend(visited.__subclasses__())
        return sorted(
            (
                subclass
                for subclass in subclasses
                if not inspect.isabstract(subclass) and ABC not in subclass.__bases__
            ),
            key=lambda subclass: subclass.__name__,
        )

    def structures(self) -> list[tuple[type[StepTypeVar], ...]]:
        """
        :return: Every sequence of :attr:`minimum_number_of_steps` up to
            :attr:`maximum_number_of_steps` steps of the concrete kinds of step, the
            shorter ones first.
        """
        return [
            structure
            for number_of_steps in range(
                self.minimum_number_of_steps, self.maximum_number_of_steps + 1
            )
            for structure in itertools.product(
                self.step_classes, repeat=number_of_steps
            )
        ]

    def step_statement(self, *, step_class: type[StepTypeVar]) -> Match[StepTypeVar]:
        """
        :param step_class: A concrete kind of step.
        :return: The statement of every step of that kind this space allows.
        """
        step = a(step_class)(...)
        conditions = self.step_conditions(step=step)
        if not conditions:
            return step
        return step.where(*conditions)

    def drawn_steps(
        self,
        *,
        step_class: type[StepTypeVar],
        number_of_steps: int,
        backend: ProbabilisticBackend,
    ) -> list[StepTypeVar]:
        """
        :param step_class: A concrete kind of step.
        :param number_of_steps: How many steps of that kind to draw.
        :param backend: Answers :meth:`step_statement`.
        :return: The drawn steps; a kind of step without parameters, fields set when it
            is created, has nothing to draw, so its steps are created.
        """
        if not any(step_field.init for step_field in dataclasses.fields(step_class)):
            return [step_class() for _ in range(number_of_steps)]
        return list(
            self.step_statement(step_class=step_class)
            .limit(n=number_of_steps)
            .evaluate(backend=backend)
        )

    def drawn_parameters(
        self,
        *,
        structures: list[tuple[type[StepTypeVar], ...]],
        model_registry: ModelRegistry,
    ) -> list[ParametersWithStepsTypeVar]:
        """
        :param structures: The kind of every step of every trial to draw, in order.
        :param model_registry: Answers the statement of the parameters of the trial and
            :meth:`step_statement`, every step drawn independently of the others.
        :return: The parameters of a trial of every structure, in order; fewer where the
            parameter space does not accept some.
        """
        if not structures:
            return []
        backend = ProbabilisticBackend(model_registry=model_registry)
        steps_of_each_class = {
            step_class: self.drawn_steps(
                step_class=step_class, number_of_steps=number_of_steps, backend=backend
            )
            for step_class, number_of_steps in Counter(
                step_class for structure in structures for step_class in structure
            ).items()
        }
        trial_parameters = self.parameter_space.drawn_parameters(
            number_of_draws=len(structures), model_registry=model_registry
        )
        parameters_of_the_structures = []
        for parameters, structure in zip(trial_parameters, structures):
            if any(
                len(steps_of_each_class[step_class]) < number_of_steps
                for step_class, number_of_steps in Counter(structure).items()
            ):
                continue
            parameters_of_the_structures.append(
                self.parameters_with_steps_type(
                    trial_parameters=parameters,
                    steps=[
                        steps_of_each_class[step_class].pop()
                        for step_class in structure
                    ],
                )
            )
        return parameters_of_the_structures


# %% drawing the structure first and the parameters second


@dataclass(kw_only=True)
class StructureThenParameters(
    ParameterSource[ParametersWithStepsTypeVar], Generic[ParametersWithStepsTypeVar]
):
    """
    Draws the structure of every trial first and its parameters second, both from the
    model of the earlier trials that succeeded.

    An :attr:`exploration_share` of the draws instead comes uniformly from the structure
    space, since the model gives a structure it never saw no probability.
    """

    structure_space: StructureSpace[ParametersWithStepsTypeVar]
    """
    The structures and parameters that may be tried.
    """

    trial_model: TrialModel[TrialWithSteps] | None = None
    """
    The model of the earlier trials; without one, or while no earlier trial succeeded,
    every draw explores.
    """

    number_of_draws: int = 10
    """
    How many parameters to draw.
    """

    exploration_share: float = 0.2
    """
    The share of the draws that come uniformly from the structure space.
    """

    draw_seed: int = 0
    """
    Seeds the draws, so the same source draws the same parameters.
    """

    def parameters_to_try(self) -> list[ParametersWithStepsTypeVar]:
        # the probabilistic models draw from numpy's global random state
        np.random.seed(self.draw_seed)
        generator = np.random.default_rng(self.draw_seed)
        number_explored = (
            round(self.exploration_share * self.number_of_draws)
            if self.success_is_possible
            else self.number_of_draws
        )
        return [
            *self.explored(number_of_draws=number_explored, generator=generator),
            *self.exploited(number_of_draws=self.number_of_draws - number_explored),
        ]

    @property
    def success_is_possible(self) -> bool:
        """
        Whether there is a model of earlier trials of which some succeeded.
        """
        return self.trial_model is not None and any(
            trial.succeeded for trial in self.trial_model.trials
        )

    def explored(
        self, *, number_of_draws: int, generator: np.random.Generator
    ) -> list[ParametersWithStepsTypeVar]:
        """
        :param number_of_draws: How many parameters to draw.
        :param generator: Where the draws of the structures come from.
        :return: Parameters of structures drawn uniformly from the structure space, and
            of values drawn uniformly from where it allows them.
        """
        structures = self.structure_space.structures()
        return self.structure_space.drawn_parameters(
            structures=[
                structures[index]
                for index in generator.integers(len(structures), size=number_of_draws)
            ],
            model_registry=UniformPriorRegistry(),
        )

    def registry_of_successes(self) -> RelationalCircuitRegistry:
        """
        :return: The registry of the model of the successful earlier trials, whose
            structures have as many steps as the structure space allows.
        """
        return RelationalCircuitRegistry(
            relational_probabilistic_circuit=self.trial_model.circuit_of_successes,
            open_structure_limits=OpenStructureLimits(
                minimum_number_of_parts=self.structure_space.minimum_number_of_steps,
                maximum_number_of_parts=self.structure_space.maximum_number_of_steps,
            ),
        )

    def structures_given_success(self) -> StructureDistribution:
        """
        :return: The distribution over the structures of the successful earlier trials
            of as many steps as the structure space allows.
        """
        return self.registry_of_successes().structure_distribution(
            statement=a(self.trial_model.trial_type)(...)
        )

    def exploited(self, *, number_of_draws: int) -> list[ParametersWithStepsTypeVar]:
        """
        :param number_of_draws: How many parameters to draw.
        :return: Parameters of trials drawn from the model of the successful earlier
            trials of as many steps as the structure space allows, the structure of
            each first and its values given that structure second; drawn from that
            model, the trials succeed without the statement saying so.
        """
        if number_of_draws == 0:
            return []
        backend = ProbabilisticBackend(
            model_registry=self.registry_of_successes(),
            number_of_samples=number_of_draws,
        )
        return [
            self.structure_space.parameters_with_steps_type(
                trial_parameters=trial.parameters, steps=trial.steps
            )
            for trial in a(self.trial_model.trial_type)(...).evaluate(backend=backend)
        ]
