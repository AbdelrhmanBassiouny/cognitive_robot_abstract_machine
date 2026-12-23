"""
Tests of dataclasses whose fields are validated when an instance is made or read from
JSON.
"""

from __future__ import annotations

import dataclasses
import importlib
import sys

import pytest
from pydantic import ValidationError

import krrood.adapters.validated_dataclass
from krrood.adapters.exceptions import PydanticNotInstalled
from krrood.adapters.json_serializer import from_json, to_json
from ..dataset.validated_dataclasses import (
    LabelledMeasurement,
    Measurement,
    MeasurementSeries,
)

# %% subclasses are validated dataclasses without a decorator


def test_subclass_is_a_dataclass() -> None:
    assert [field.name for field in dataclasses.fields(LabelledMeasurement)] == [
        "value",
        "label",
    ]


def test_fields_are_keyword_only() -> None:
    assert all(field.kw_only for field in dataclasses.fields(LabelledMeasurement))


def test_value_is_converted_to_its_field_type() -> None:
    assert Measurement(value="1.5").value == 1.5


def test_inherited_field_of_a_subclass_is_validated() -> None:
    with pytest.raises(ValidationError):
        LabelledMeasurement(value="not a number", label="length")


# %% JSON


def test_json_round_trip_keeps_nested_objects() -> None:
    series = MeasurementSeries(values=[Measurement(value=1.0), Measurement(value=2.0)])
    assert from_json(to_json(series)) == series


def test_nested_object_is_read_as_the_class_of_its_field() -> None:
    series = MeasurementSeries._from_json(data={"values": [{"value": 3.0}]})
    assert series == MeasurementSeries(values=[Measurement(value=3.0)])


def test_key_without_a_field_is_ignored() -> None:
    assert Measurement._from_json(data={"value": 1.0, "unit": "m"}) == Measurement(
        value=1.0
    )


@pytest.mark.parametrize("invalid_measurement", [{"value": "heavy"}, {}])
def test_error_names_the_place_of_a_wrong_or_missing_value(
    invalid_measurement: dict[str, str],
) -> None:
    with pytest.raises(ValidationError) as raised:
        MeasurementSeries._from_json(data={"values": [invalid_measurement]})

    assert [error["loc"] for error in raised.value.errors()] == [("values", 0, "value")]


# %% without pydantic


def test_importing_without_pydantic_names_what_to_install(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module_name = krrood.adapters.validated_dataclass.__name__
    monkeypatch.delitem(sys.modules, module_name)
    monkeypatch.setitem(sys.modules, "pydantic", None)

    with pytest.raises(PydanticNotInstalled):
        importlib.import_module(module_name)
