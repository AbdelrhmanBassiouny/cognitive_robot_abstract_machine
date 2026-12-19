"""
Learning a model of where grasps lift an object, from the attempts of one task, and
handing it to the object's annotation.

The model is a relational probabilistic circuit over
:class:`~semantic_digital_twin.grasping.surface_grasp.SurfaceGrasp` and its result,
fitted with a joint probability tree. Asked through the statement of where the
annotation may be grasped, with lifting required, it answers with grasps it expects to
lift the object.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from typing_extensions import List, Optional, Type

from experiments.grasp_learning.records import GraspAttempt, GraspLearningTask
from krrood.adapters.json_serializer import from_json, to_json
from krrood.parametrization.model_registries import RelationalCircuitRegistry
from krrood.probabilistic_models.learning.structure.jpt.jpt import JointProbabilityTree
from krrood.probabilistic_models.probabilistic_circuit.relational.relational_probabilistic_circuit import (
    RelationalProbabilisticCircuit,
)
from semantic_digital_twin.grasping.grasp_candidates import GraspCandidate
from semantic_digital_twin.grasping.object_relative_grasp import GraspResult
from semantic_digital_twin.grasping.surface_grasp import SurfaceGrasp
from semantic_digital_twin.robots.robot_parts import EndEffector
from semantic_digital_twin.semantic_annotations.mixins import IsGraspable

# %% the model


@dataclass
class GraspModel:
    """
    A model of where grasps lift an object, learned for one task.
    """

    task: GraspLearningTask
    """
    The task the model was learned for.
    """

    circuit: str
    """
    The fitted relational circuit over the grasp and its result, as JSON.
    """

    number_of_attempts: int
    """
    How many attempts the model was learned from.
    """

    lift_rate_of_attempts: float
    """
    The share of those attempts that lifted the object.
    """

    verified_lift_rate: Optional[float] = None
    """
    The share of attempts with grasps drawn from this model that lifted the object;
    ``None`` until the model is verified.
    """

    def model_registry(self) -> RelationalCircuitRegistry:
        """
        :return: A model registry that answers statements about surface grasps with this
            model.
        """
        return RelationalCircuitRegistry(
            relational_probabilistic_circuit=from_json(json.loads(self.circuit))
        )


# %% learning


@dataclass
class GraspModelLearner:
    """
    Learns a grasp model from the attempts of one task.
    """

    minimum_attempts_per_leaf: int = 10
    """
    The fewest attempts a leaf of the joint probability tree describes, which keeps the
    model from fitting single attempts.
    """

    def learn(
        self, task: GraspLearningTask, attempts: List[GraspAttempt]
    ) -> GraspModel:
        """
        :param task: The task the attempts belong to.
        :param attempts: Attempts of that task, each grasp with its result.
        :return: The model learned from them, not yet verified.
        """
        grasps = [attempt.grasp for attempt in attempts]
        relational_circuit = RelationalProbabilisticCircuit(
            learning_method=JointProbabilityTree(
                min_samples_per_leaf=self.minimum_attempts_per_leaf
            ),
        ).fit(instances=grasps, class_=SurfaceGrasp)
        return GraspModel(
            task=task,
            circuit=json.dumps(to_json(relational_circuit)),
            number_of_attempts=len(attempts),
            lift_rate_of_attempts=sum(grasp.result.lifted for grasp in grasps)
            / len(grasps),
        )


# %% handing models to annotations


@dataclass
class GraspModelLibrary:
    """
    The grasp models learned so far, handed to the annotations of the objects they were
    learned for.
    """

    models: List[GraspModel] = field(default_factory=list)
    """
    The models, of any tasks.
    """

    def model_for(
        self, graspable: IsGraspable, gripper: Type[EndEffector]
    ) -> Optional[GraspModel]:
        """
        :param graspable: The object to grasp.
        :param gripper: The type of the gripper that grasps.
        :return: The latest model learned for grasping the object's grasped part with
            that gripper; ``None`` if there is none.
        """
        task = GraspLearningTask.of_graspable(graspable, gripper)
        matching = [model for model in self.models if model.task == task]
        if not matching:
            return None
        return matching[-1]

    def grasp_candidates(
        self, graspable: IsGraspable, gripper: Type[EndEffector]
    ) -> List[GraspCandidate]:
        """
        :param graspable: The object to grasp.
        :param gripper: The type of the gripper that grasps.
        :return: Grasps the learned model expects to lift the object; without a model,
            the grasps the annotation offers by itself.
        """
        model = self.model_for(graspable, gripper)
        if model is None:
            return graspable.grasp_candidates()
        return graspable.grasp_candidates(
            model_registry=model.model_registry(),
            result_pattern=GraspResult.lifting_pattern,
        )
