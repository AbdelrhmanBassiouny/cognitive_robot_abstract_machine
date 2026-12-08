"""
The probabilistic models learned from trials, which the queries of the entity query
language ask what made the trials succeed and where to try next.
"""

from __future__ import annotations

import copy
import itertools
from dataclasses import dataclass, field
from functools import cached_property

from typing_extensions import Generic

from krrood.probabilistic_models.causal_structure.domain_causal_knowledge import (
    DomainCausalKnowledge,
)
from krrood.probabilistic_models.causal_structure.learning import (
    CausalStructureLearner,
    LearnedCausalStructure,
    PeterClarkStructureLearner,
    RelationalCausalStructureLearner,
)
from krrood.probabilistic_models.learning.structure.jpt.jpt import JointProbabilityTree
from krrood.probabilistic_models.learning.structure.jpt.variables import (
    infer_variables_from_dataframe,
)
from krrood.probabilistic_models.learning.learning_method import (
    LayeredLearning,
    LearningMethod,
)
from krrood.probabilistic_models.learning.structure.row_kernel_mixture import (
    RowKernelMixture,
)
from krrood.probabilistic_models.probabilistic_circuit.causal.causal_circuit import (
    CausalCircuit,
    MarginalDeterminismTreeNode,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.part_learning_methods import (
    PartLearningMethods,
)
from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
    RelationalProbabilisticCircuit,
)

from krrood.class_diagrams.class_diagram import ClassDiagram
from krrood.entity_query_language.factories import variable
from krrood.parametrization.feature_extraction.feature_extractor import FeatureExtractor
from krrood.parametrization.model_registries import (
    CausalCircuitRegistry,
    DictRegistry,
)
from krrood.parametrization.probabilistic_backend import ProbabilisticBackend
from krrood.parametrization.trials.exceptions import NoSuccessfulTrials
from krrood.parametrization.trials.records import (
    ParametersTypeVar,
    TrialTypeVar,
)
from krrood.patterns.subclass_safe_generic import SubClassSafeGeneric

# %% what the trials of one behaviour tell


@dataclass(kw_only=True)
class TrialModel(Generic[TrialTypeVar], SubClassSafeGeneric):
    """
    A joint model of the parameters, measurements and outcomes of trials, with the
    causal structure learned from them, for queries of what made them succeed.

    A subclass binds the type of the trials. No learned edge points back in time from
    the outcome to the measurements or from these to the parameters.
    """

    trials: list[TrialTypeVar]
    """
    The trials learned from.
    """

    learning_method: LearningMethod = field(
        default_factory=lambda: LayeredLearning(
            JointProbabilityTree(minimum_samples_per_leaf=20), folds_layers=True
        )
    )
    """
    What the joint model is fitted with; leaves of at least 20 trials keep a success
    probability from resting on a handful of trials.
    """

    part_learning_methods: PartLearningMethods = field(
        default_factory=lambda: PartLearningMethods(
            LayeredLearning(JointProbabilityTree(), folds_layers=True)
        )
    )
    """
    What the parts of the trials, such as their steps, are fitted with; each fits the
    same type of circuit as :attr:`learning_method`.
    """

    structure_learner: CausalStructureLearner = field(
        default_factory=PeterClarkStructureLearner
    )
    """
    What learns the causal structure, keeping an edge only where its independence test
    rejects independence at its significance level.
    """

    @cached_property
    def trial_type(self) -> type[TrialTypeVar]:
        """
        The type of the trials, as the subclass binds it.
        """
        return self.get_type_of_generic_parameter(parameter=TrialTypeVar)

    @cached_property
    def circuit(self) -> RelationalProbabilisticCircuit:
        """
        The joint model of every feature of the trials.
        """
        return self.fit_circuit(trials=self.trials)

    @cached_property
    def circuit_of_successes(self) -> RelationalProbabilisticCircuit:
        """
        The joint model of every feature of the successful trials, which is the model of
        the trials given that they succeed.

        :raises NoSuccessfulTrials: If no trial succeeded.
        """
        successful = [trial for trial in self.trials if trial.succeeded]
        if not successful:
            raise NoSuccessfulTrials(number_of_trials=len(self.trials))
        return self.fit_circuit(trials=successful)

    def fit_circuit(
        self, *, trials: list[TrialTypeVar]
    ) -> RelationalProbabilisticCircuit:
        """
        Fit the joint model of every feature of the given trials.

        :param trials: Trials of :attr:`trial_type`.
        :return: The joint model of every feature of the trials, fitted with copies of
            :attr:`learning_method` and :attr:`part_learning_methods`, which themselves
            stay unfitted.
        """
        return RelationalProbabilisticCircuit(
            learning_method=copy.deepcopy(self.learning_method),
            part_learning_methods=copy.deepcopy(self.part_learning_methods),
        ).fit(instances=trials, class_=self.trial_type)

    @cached_property
    def registry(self) -> DictRegistry:
        """
        Answers queries of the probabilities of features of the trials.
        """
        return DictRegistry(
            models={self.trial_type: self.circuit.class_probabilistic_circuit}
        )

    @cached_property
    def causal_registry(self) -> CausalCircuitRegistry:
        """
        Answers causal queries of the trials, with every parameter and measurement as a
        cause that can be searched.
        """
        class_circuit = self.circuit.class_probabilistic_circuit
        trial = variable(self.trial_type, domain=[])
        cause_prefixes = (
            f"{trial.parameters._name_}.",
            f"{trial.measurements._name_}.",
        )
        causes = [
            circuit_variable
            for circuit_variable in class_circuit.variables
            if circuit_variable.name.startswith(cause_prefixes)
        ]
        [outcome] = [
            circuit_variable
            for circuit_variable in class_circuit.variables
            if circuit_variable.name == trial.succeeded._name_
        ]
        return CausalCircuitRegistry(
            circuits={
                self.trial_type: CausalCircuit.from_probabilistic_circuit(
                    class_circuit,
                    MarginalDeterminismTreeNode.from_variable_order(causes),
                    causes,
                    [outcome],
                )
            }
        )

    def domain_knowledge(self) -> DomainCausalKnowledge:
        """
        Order the features of the trials in time.

        :return: The order in time of the features: the starting state, then the
            parameters with the counts of the parts of every relation of the trial,
            such as its steps, and of their successions, the measurements and last the
            outcome.
        """
        trial = variable(self.trial_type, domain=[])
        names = [
            circuit_variable.name
            for circuit_variable in self.circuit.class_probabilistic_circuit.variables
        ]
        count_names = set(
            itertools.chain.from_iterable(
                relation.count_names + relation.transition_count_names
                for relation in self.circuit.exchangeable_relations
            )
        )
        return DomainCausalKnowledge(
            tiers=[
                [name for name in names if name == trial.starting_state_id._name_],
                [
                    name
                    for name in names
                    if self.is_parameter_or_count_name(
                        name=name,
                        parameters_prefix=f"{trial.parameters._name_}.",
                        count_names=count_names,
                    )
                ],
                [
                    name
                    for name in names
                    if name.startswith(f"{trial.measurements._name_}.")
                ],
                [name for name in names if name == trial.succeeded._name_],
            ]
        )

    @staticmethod
    def is_parameter_or_count_name(
        *, name: str, parameters_prefix: str, count_names: set[str]
    ) -> bool:
        """
        Tell whether a feature is known when the trial starts with its parameters.

        :param name: The name of a feature of the trials.
        :param parameters_prefix: What the name of every parameter starts with.
        :param count_names: The names of the counts of the relations of the trial.
        :return: Whether the feature is a parameter or one of the counts.
        """
        return name.startswith(parameters_prefix) or name in count_names

    @cached_property
    def causal_structure(self) -> LearnedCausalStructure:
        """
        The causal structure of the features of the trials.
        """
        return RelationalCausalStructureLearner(
            ClassDiagram(classes=self.classes_of_the_trials()),
            self.structure_learner,
        ).learn(self.circuit, self.trials, self.domain_knowledge())

    def classes_of_the_trials(self) -> list[type]:
        """
        :return: The type of the trials and every class a feature of them belongs to.
        """
        return list(
            dict.fromkeys(
                [
                    self.trial_type,
                    *(
                        feature._owner_class_
                        for feature in self.circuit.feature_extractor.features
                    ),
                ]
            )
        )

    @cached_property
    def causal_backend(self) -> ProbabilisticBackend:
        """
        Answers causal queries of the trials, adjusting by the learned structure; a
        query that marks no cause ranks only the features the structure joins to the
        effect.
        """
        return ProbabilisticBackend(
            model_registry=self.causal_registry,
            causal_structures={self.trial_type: self.causal_structure},
        )

    def registry_near_successes(
        self, *, learning_method: LearningMethod | None = None
    ) -> DictRegistry:
        """
        :param learning_method: What the parameters of the successful trials are
            fitted with; by default a kernel on each, as wide as the
            parameters of all trials vary.
        :return: Draws the parameters of the next trials near those that succeeded.
        :raises NoSuccessfulTrials: If no trial succeeded.
        """
        successful = [trial.parameters for trial in self.trials if trial.succeeded]
        if not successful:
            raise NoSuccessfulTrials(number_of_trials=len(self.trials))
        every_parameters = [trial.parameters for trial in self.trials]
        extractor = FeatureExtractor.from_instances(instances=every_parameters)
        model = (learning_method or RowKernelMixture()).fit(
            extractor.create_dataframe(instances=successful),
            infer_variables_from_dataframe(
                extractor.create_dataframe(instances=every_parameters)
            ),
        )
        parameter_type = self.trial_type.get_type_of_generic_parameter(
            parameter=ParametersTypeVar
        )
        return DictRegistry(models={parameter_type: model})
