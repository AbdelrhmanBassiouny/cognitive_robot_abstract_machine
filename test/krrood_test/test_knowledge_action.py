"""
Tests for :class:`~krrood.knowledge_action.KnowledgeAction`: the parameters every kind
of knowledge action has, the types a kind binds, and that the base needs no query
language.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from typing_extensions import Any

import krrood.entity_query_language
import krrood.knowledge_action
from krrood.entity_query_language.factories import ConditionType
from krrood.knowledge_action import EffectType, KnowledgeAction, PreconditionType
from krrood.planning.assertive_knowledge_action import AssertiveKnowledgeAction
from krrood.planning.effect import Effect

from .dataset import import_with_blocked_modules
from .dataset.door_actions import HingedDoor, OpenDoor, OpeningAngleChange

# %% parameters


def test_parameters_are_the_fields_passed_to_the_constructor() -> None:
    """
    The duration is a field, but the constructor does not take it.
    """
    assert [parameter.name for parameter in OpenDoor.parameters] == [
        "door",
        "target_opening_angle",
    ]


def test_parameter_values_are_the_objects_a_ground_action_holds() -> None:
    """
    Every parameter, and only a parameter, has its value under its name.
    """
    door = HingedDoor()
    action = OpenDoor(door=door, target_opening_angle=1.5)
    assert action.parameter_values == {"door": door, "target_opening_angle": 1.5}


# %% kinds of knowledge actions


def test_a_kind_of_action_states_its_precondition_and_effects() -> None:
    """
    An action is instantiable only once its kind supplies both.
    """
    assert KnowledgeAction.__abstractmethods__ == {
        KnowledgeAction.precondition.__name__,
        KnowledgeAction.effects.__name__,
    }


@pytest.mark.parametrize(
    "action_class, precondition_type, effect_type",
    [
        (OpenDoor, bool, OpeningAngleChange),
        (AssertiveKnowledgeAction, ConditionType, Effect),
    ],
)
def test_a_kind_of_action_binds_the_types_of_its_precondition_and_effects(
    action_class: type[KnowledgeAction], precondition_type: Any, effect_type: type
) -> None:
    """
    An assertive knowledge action is one kind, on query conditions and state effects.
    """
    assert (
        action_class.get_type_of_generic_parameter(parameter=PreconditionType),
        action_class.get_type_of_generic_parameter(parameter=EffectType),
    ) == (precondition_type, effect_type)


# %% independence of the query language


def test_the_base_loads_without_the_entity_query_language() -> None:
    """
    A fresh interpreter in which the entity query language cannot be imported still
    imports the base.
    """
    loading = subprocess.run(
        [
            sys.executable,
            "-I",
            str(Path(import_with_blocked_modules.__file__)),
            "--blocked",
            krrood.entity_query_language.__name__,
            "--modules",
            krrood.knowledge_action.__name__,
        ],
        capture_output=True,
        text=True,
    )
    assert loading.returncode == 0, loading.stderr
