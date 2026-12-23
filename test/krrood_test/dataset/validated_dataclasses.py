"""
Classes read from data whose shape another program controls.
"""

from __future__ import annotations

from dataclasses import field

from krrood.adapters.validated_dataclass import ValidatedDataclass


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


class RemarkHolder(ValidatedDataclass):
    """
    Holds instances of an unsupported class that is defined after this one.
    """

    remarks: list[Remark]
    """
    The remarks held.
    """


class Remark:
    """
    A class that is not a validated dataclass.
    """
