"""
A pattern whose single positional ``...`` leaves every field it does not state to be
drawn, and copies of patterns.
"""

from __future__ import annotations

import pytest

from krrood.entity_query_language.exceptions import (
    PatternWithConditionsCopied,
    PositionalArgumentsInMatchPattern,
)
from krrood.entity_query_language.factories import a

from ..dataset.throwing_trials import ReleasePoint, ThrowParameters

# %% fields left to be drawn


def test_every_unstated_field_of_a_plain_value_is_left_to_be_drawn():
    pattern = a(ThrowParameters)(...)
    assert pattern._kwargs_["angle"] is ...
    assert pattern._kwargs_["speed"] is ...


def test_an_unstated_field_holding_a_dataclass_gets_the_pattern_of_that_dataclass():
    release = a(ThrowParameters)(...)._kwargs_["release"]
    assert release._type_ is ReleasePoint
    assert release._kwargs_["height"] is ...


def test_a_stated_value_replaces_the_field_left_to_be_drawn():
    pattern = a(ThrowParameters)(..., speed=3.0)
    assert pattern._kwargs_["speed"] == 3.0
    assert pattern._kwargs_["angle"] is ...


def test_a_pattern_without_the_ellipsis_states_only_its_fields():
    assert a(ThrowParameters)(speed=3.0)._kwargs_ == {"speed": 3.0}


def test_another_positional_argument_is_no_pattern():
    with pytest.raises(PositionalArgumentsInMatchPattern):
        a(ThrowParameters)(3.0)


# %% copies of patterns


def test_a_copy_of_a_resolved_pattern_is_unresolved():
    pattern = a(ThrowParameters)(...)
    pattern.resolve()
    copy = pattern._pattern_copy_(replaced_values={})
    assert not copy._resolved_
    assert not copy._kwargs_["release"]._resolved_
    assert copy._kwargs_["release"] is not pattern._kwargs_["release"]


def test_a_copy_takes_the_replaced_values():
    copy = a(ThrowParameters)(...)._pattern_copy_(replaced_values={"speed": 2.0})
    assert copy._kwargs_["speed"] == 2.0
    assert copy._kwargs_["angle"] is ...


def test_copying_a_pattern_with_conditions_raises():
    pattern = a(ThrowParameters)(...)
    pattern.where(pattern.speed > 1.0)
    with pytest.raises(PatternWithConditionsCopied):
        pattern._pattern_copy_(replaced_values={})


def test_a_copy_does_without_the_conditions_its_pattern_satisfies():
    pattern = a(ThrowParameters)(...)
    pattern.where(pattern.speed > 1.0)
    copy = pattern._pattern_copy_(
        replaced_values={"speed": 2.0},
        satisfied_conditions=tuple(pattern._where_conditions_),
    )
    assert copy._kwargs_["speed"] == 2.0
    assert copy._where_conditions_ == []
