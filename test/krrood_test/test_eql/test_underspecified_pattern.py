"""
The pattern of a dataclass that leaves every field it is not given to be drawn.
"""

from __future__ import annotations

from krrood.entity_query_language.factories import underspecified_pattern

from ..dataset.throwing_trials import ReleasePoint, ThrowParameters

# %% fields left open


def test_every_field_of_a_plain_value_is_left_open():
    pattern = underspecified_pattern(pattern_type=ThrowParameters)
    assert pattern._kwargs_["angle"] is ...
    assert pattern._kwargs_["speed"] is ...


def test_a_field_holding_a_dataclass_gets_the_pattern_of_that_dataclass():
    pattern = underspecified_pattern(pattern_type=ThrowParameters)
    release = pattern._kwargs_["release"]
    assert release._type_ is ReleasePoint
    assert release._kwargs_["height"] is ...


# %% stated values


def test_a_stated_value_replaces_the_open_field():
    pattern = underspecified_pattern(
        pattern_type=ThrowParameters, stated_values={"speed": 3.0}
    )
    assert pattern._kwargs_["speed"] == 3.0
    assert pattern._kwargs_["angle"] is ...
