"""
Tests of dataclasses whose fields are validated when an instance is made or read from
JSON.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import date, datetime, time, timedelta, timezone

import pytest
from pydantic import ValidationError
from typing_extensions import Any, Dict, List

from krrood.adapters.exceptions import (
    InstanceNotRestorableError,
    UnsupportedFieldError,
)
from krrood.adapters.json_field import JSONField
from krrood.adapters.json_serializer import from_json, to_json
from krrood.adapters.validated_dataclass import ValidatedDataclass
from ..dataset.example_classes import GenericJSONSerializableClass
from ..dataset.referenced_objects import ElementHolder, ReaderOwnedElement
from ..dataset.validated_dataclasses import (
    LabelledMeasurement,
    Measurement,
    MeasurementSeries,
    RemarkHolder,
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


@pytest.mark.parametrize(
    "field_type, value",
    [
        (JSONField, JSONField.TYPE),
        (date, date(2026, 1, 31)),
        (datetime, datetime(2026, 1, 31, 8, 30, tzinfo=timezone.utc)),
        (time, time(8, 30)),
        (timedelta, timedelta(days=-1, microseconds=1)),
        (frozenset[str] | None, frozenset({"indoor", "night"})),
        (tuple[int, float], (1, 2.5)),
        (tuple[bool, ...], (True, False)),
        (dict[date, list[Measurement]], {date.max: [Measurement(value=1.0)]}),
    ],
)
def test_supported_type_survives_a_round_trip(field_type: Any, value: Any) -> None:
    holder_type = type(
        "Holder", (ValidatedDataclass,), {"__annotations__": {"held": field_type}}
    )
    holder = holder_type(held=value)
    assert (
        holder_type._from_json(data=json.loads(json.dumps(to_json(holder)))) == holder
    )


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


# %% values that would be lost


def test_instance_of_a_subclass_is_not_written() -> None:
    series = MeasurementSeries(values=[LabelledMeasurement(value=1.0, label="length")])
    with pytest.raises(InstanceNotRestorableError) as raised:
        to_json(series)

    assert raised.value.instance is series
    assert raised.value.restored == MeasurementSeries(values=[Measurement(value=1.0)])


@pytest.mark.parametrize("wrong_value", ["heavy", None])
def test_wrong_value_assigned_later_is_not_written(wrong_value: str | None) -> None:
    series = MeasurementSeries(values=[Measurement(value=1.0)])
    series.values[0].value = wrong_value
    with pytest.raises(ValidationError) as raised:
        to_json(series)

    assert [error["loc"] for error in raised.value.errors()] == [("values", 0, "value")]


# %% unsupported fields


@pytest.mark.parametrize(
    "field_type",
    [
        Any,
        list,
        List,
        dict[str, Dict],
        int | str,
        Measurement | LabelledMeasurement,
        Measurement | ReaderOwnedElement | None,
        ReaderOwnedElement,
        dict[str, list[ElementHolder]],
        GenericJSONSerializableClass[int],
        ValidatedDataclass,
    ],
)
def test_unsupported_field_type_is_refused(field_type: Any) -> None:
    with pytest.raises(UnsupportedFieldError) as raised:
        type("Holder", (ValidatedDataclass,), {"__annotations__": {"held": field_type}})

    assert raised.value.owner.__name__ == "Holder"
    assert raised.value.field.name == "held"


def test_unsupported_field_type_defined_later_is_refused_at_first_use() -> None:
    with pytest.raises(UnsupportedFieldError) as raised:
        RemarkHolder(remarks=[])

    assert raised.value.owner is RemarkHolder


def test_field_left_out_of_the_comparison_is_refused() -> None:
    with pytest.raises(UnsupportedFieldError):

        class Holder(ValidatedDataclass):
            held: int = dataclasses.field(compare=False)


def test_field_only_given_to_the_constructor_is_refused() -> None:
    with pytest.raises(UnsupportedFieldError) as raised:

        class Holder(ValidatedDataclass):
            scale: dataclasses.InitVar[float] = 1.0

    assert raised.value.field.name == "scale"


def test_field_neither_given_nor_defaulted_is_refused() -> None:
    with pytest.raises(UnsupportedFieldError) as raised:

        class Holder(ValidatedDataclass):
            doubled: float = dataclasses.field(init=False)

    assert raised.value.field.name == "doubled"
