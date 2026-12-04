"""
Trials that record the steps they went through, as an ordered relation whose parts are
of a concrete class per kind of step, which the relational models learn a template and
an order of.
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from typing_extensions import Generic, TypeVar

from krrood.patterns.subclass_safe_generic import SubClassSafeGeneric
from krrood.parametrization.trials.records import (
    MeasurementsTypeVar,
    ParametersTypeVar,
    Trial,
    TrialParameters,
)

# %% one step of a trial


@dataclass(kw_only=True)
class TrialStep(ABC):
    """
    One step of a trial, such as winding up before a throw.

    A behaviour subclasses it once for its steps, and that class once per kind of step,
    with the parameters of the kind as its fields.
    """


StepTypeVar = TypeVar("StepTypeVar", bound=TrialStep)
"""
The steps of a behaviour.
"""

# %% a trial made of steps


@dataclass(kw_only=True)
class TrialWithSteps(
    Trial[ParametersTypeVar, MeasurementsTypeVar],
    Generic[ParametersTypeVar, MeasurementsTypeVar, StepTypeVar],
):
    """
    A trial that records the steps it went through.
    """

    steps: list[StepTypeVar]
    """
    The steps the trial went through, in the order they ran.
    """


TrialWithStepsTypeVar = TypeVar("TrialWithStepsTypeVar", bound=TrialWithSteps)
"""
A trial that records the steps it went through.
"""

# %% what a trial with steps is tried with


@dataclass(kw_only=True)
class ParametersWithSteps(
    TrialParameters, Generic[ParametersTypeVar, StepTypeVar], SubClassSafeGeneric
):
    """
    What a trial with steps is tried with: the parameters of the trial and the steps to
    take, in order, each with its own parameters.

    A subclass binds the parameters of the trial and the step class.
    """

    trial_parameters: ParametersTypeVar
    """
    The parameters of the trial.
    """

    steps: list[StepTypeVar]
    """
    The steps to take, in order.
    """


ParametersWithStepsTypeVar = TypeVar(
    "ParametersWithStepsTypeVar", bound=ParametersWithSteps
)
"""
What a trial with steps is tried with.
"""
