"""
Tests of dataclasses whose fields are validated when an instance is made or read from
JSON.
"""

from __future__ import annotations

import dataclasses

import pytest
from pydantic import ValidationError
from pydantic_core import PydanticSerializationError

from krrood.adapters.exceptions import SubclassInstanceNotSerializableError
from krrood.adapters.json_serializer import from_json, to_json
from krrood.adapters.validated_dataclass import ValidatedDataclass
from ..dataset.referenced_objects import (
    ReaderOwnedElement,
    ReaderOwnedElementReferenceWriter,
    ReaderOwnedElementTracker,
)
from ..dataset.validated_dataclasses import (
    LabelledMeasurement,
    LabelledOrPlainMeasurement,
    Measurement,
    MeasurementOrRemark,
    MeasurementSeries,
    ValidatedElementHolder,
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


# %% nested instances of a subclass


@pytest.mark.parametrize(
    "holder",
    [
        MeasurementSeries(values=[LabelledMeasurement(value=1.0, label="length")]),
        MeasurementOrRemark(noted=LabelledMeasurement(value=1.0, label="length")),
    ],
)
def test_subclass_instance_in_a_field_of_its_base_is_not_written(
    holder: ValidatedDataclass,
) -> None:
    error = SubclassInstanceNotSerializableError(
        declared_class=Measurement, instance_class=LabelledMeasurement
    )
    with pytest.raises(PydanticSerializationError) as raised:
        to_json(holder)

    assert str(error) in str(raised.value)


def test_subclass_named_by_its_field_survives_a_round_trip() -> None:
    holder = LabelledOrPlainMeasurement(
        measurement=LabelledMeasurement(value=1.0, label="length")
    )
    assert from_json(to_json(holder)) == holder


# %% nested objects with a serialization of their own


def test_nested_object_is_written_and_read_by_its_own_serialization() -> None:
    element = ReaderOwnedElement(key="cup")
    holder = ValidatedElementHolder(elements=[element])

    data = to_json(holder)

    assert data["elements"] == [to_json(element)]
    assert from_json(data) == holder


def test_nested_serialization_receives_the_keyword_arguments() -> None:
    element = ReaderOwnedElement(key="cup")
    tracker = ReaderOwnedElementTracker()
    tracker.add(key=element.key, tracked_object=element)
    reference_writer = ReaderOwnedElementReferenceWriter()

    data = to_json(
        ValidatedElementHolder(elements=[element]), **reference_writer.create_kwargs()
    )

    assert data["elements"] == [reference_writer.write_reference(obj=element)]
    assert from_json(data, **tracker.create_kwargs()).elements[0] is element


def test_value_no_serialization_wrote_is_rejected_with_its_place() -> None:
    with pytest.raises(ValidationError) as raised:
        ValidatedElementHolder._from_json(data={"elements": ["cup"]})

    assert [error["loc"] for error in raised.value.errors()] == [("elements", 0)]
