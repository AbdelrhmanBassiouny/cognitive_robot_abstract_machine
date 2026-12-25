"""
Tests for :class:`~krrood.knowledge_action.KnowledgeAction`: the parameters every kind
of knowledge action has, frozen or mutable, and that the base needs no query language.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import krrood.entity_query_language
import krrood.knowledge_action
from krrood.knowledge_action import KnowledgeAction

from .dataset import import_with_blocked_modules
from .dataset.door_actions import CloseDoor, HingedDoor, OpenDoor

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


def test_a_frozen_action_has_parameters_and_parameter_values() -> None:
    """
    A kind of knowledge action may be a frozen dataclass.
    """
    door = HingedDoor(opening_angle=1.5)
    action = CloseDoor(door=door)
    assert [parameter.name for parameter in CloseDoor.parameters] == ["door"]
    assert action.parameter_values == {"door": door}


# %% kinds of knowledge actions


def test_a_kind_of_action_states_its_precondition_and_effects() -> None:
    """
    An action is instantiable only once its kind supplies both.
    """
    assert KnowledgeAction.__abstractmethods__ == {
        KnowledgeAction.precondition.__name__,
        KnowledgeAction.effects.__name__,
    }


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
