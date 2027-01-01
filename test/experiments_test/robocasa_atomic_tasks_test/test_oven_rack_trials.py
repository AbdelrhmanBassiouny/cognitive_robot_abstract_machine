"""
Trials of the PandaOmron pulling the oven's rack of RoboCasa's SlideOvenRack out.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from experiments.robocasa_atomic_tasks.oven_rack_trials import (
    OvenRackMeasurements,
    OvenRackParameters,
    OvenRackSpace,
    OvenRackTrial,
    OvenRackTrialsInADatabase,
)
from krrood.parametrization.model_registries import UniformPriorRegistry

# %% the trials of pulling the rack out


@pytest.fixture(scope="module")
def drawn_trials() -> list[OvenRackParameters]:
    """
    Parameters drawn uniformly from the space of pulling the rack out.
    """
    return OvenRackSpace().drawn_parameters(
        number_of_draws=64, model_registry=UniformPriorRegistry()
    )


def test_every_drawn_trial_lies_within_the_space(
    drawn_trials: list[OvenRackParameters],
):
    space = OvenRackSpace()

    for parameters in drawn_trials:
        for value, bounds in (
            (parameters.corner_inset, space.corner_inset),
            (parameters.torso_height, space.torso_height),
            (
                parameters.surroundings_buffer_zone_distance,
                space.surroundings_buffer_zone_distance,
            ),
            (parameters.touch_tolerance, space.touch_tolerance),
            (parameters.first_tilt, space.first_tilt),
        ):
            assert bounds.lower <= value < bounds.upper


# %% keeping the trials


def test_a_kept_trial_is_read_back_as_it_was_tried(
    drawn_trials: list[OvenRackParameters], tmp_path: Path
):
    store = OvenRackTrialsInADatabase(
        database_url=f"sqlite:///{tmp_path / 'trials.sqlite'}"
    )
    store.prepare()
    trial = OvenRackTrial(
        parameters=drawn_trials[0],
        measurements=OvenRackMeasurements(
            seed=0,
            rack_share=0.97,
            failure="MotionViolatedCollisionAvoidance",
            failure_message="Violated collision constraints:",
        ),
        succeeded=False,
    )

    store.add(trial=trial)

    [kept] = store.stored_trials()
    assert kept.parameters == trial.parameters
    assert kept.measurements == trial.measurements
    assert kept.succeeded is trial.succeeded
