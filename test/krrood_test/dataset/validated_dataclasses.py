"""
Classes read from data whose shape another program controls.
"""

from __future__ import annotations

from dataclasses import field

from krrood.adapters.validated_dataclass import ValidatedDataclass
from .referenced_objects import ReaderOwnedElement


class Measurement(ValidatedDataclass):
    """
    A value measured once.
    """

    value: float
    """
    The measured value.
    """


class LabelledMeasurement(Measurement):
    """
    A measurement whose value is named.
    """

    label: str
    """
    What was measured.
    """


class MeasurementSeries(ValidatedDataclass):
    """
    Measurements taken one after another, under a key krrood's own JSON uses too.
    """

    values: list[Measurement] = field(default_factory=list)
    """
    The measurements, in the order they were taken.
    """


class LabelledOrPlainMeasurement(ValidatedDataclass):
    """
    Holds a measurement in a field that names the subclass too.
    """

    measurement: Measurement | LabelledMeasurement
    """
    The measurement, with or without a label.
    """


class MeasurementOrRemark(ValidatedDataclass):
    """
    Holds what was noted down in place of a measurement.
    """

    noted: Measurement | str
    """
    The measurement, or why there is none.
    """


class ValidatedElementHolder(ValidatedDataclass):
    """
    Holds elements that have a serialization of their own.
    """

    elements: list[ReaderOwnedElement]
    """
    The elements held.
    """
