"""
Rotations are filled into a formula that is built once, which must give exactly what
building the formula from the numbers of each rotation gives.
"""

from __future__ import annotations

import itertools

import numpy as np
import pytest

import krrood.symbolic_math.symbolic_math as sm
from krrood_spatial_math.spatial_types import AxisAngle, RotationMatrix

# %% rotations at, close to and away from the angles the formulas distinguish

angles = [0.0, 1e-9, 0.7, np.pi / 2, -np.pi / 2, np.pi, -2.5]


@pytest.fixture(params=itertools.product(angles, repeat=3), ids=str)
def roll_pitch_yaw(request) -> tuple[float, float, float]:
    return request.param


# %% exactly the numbers of the formula


def test_the_matrix_of_roll_pitch_and_yaw_is_exactly_that_of_its_formula(
    roll_pitch_yaw,
):
    roll, pitch, yaw = roll_pitch_yaw
    formula = RotationMatrix._matrix_from_rpy.__wrapped__

    matrix = RotationMatrix.from_rpy(roll=roll, pitch=pitch, yaw=yaw)

    expected = formula(roll=sm.Scalar(roll), pitch=sm.Scalar(pitch), yaw=sm.Scalar(yaw))
    assert np.array_equal(matrix.to_np(), expected.to_np())


def test_the_axis_angle_of_a_rotation_is_exactly_that_of_its_formula(roll_pitch_yaw):
    roll, pitch, yaw = roll_pitch_yaw
    rotation = RotationMatrix.from_rpy(roll=roll, pitch=pitch, yaw=yaw)
    formula = AxisAngle._axis_and_angle_from_rotation.__wrapped__

    axis_angle = rotation.axis_angle

    expected = formula(rotation=rotation.generic_matrix[:3, :3])
    actual = [*axis_angle.axis.to_np()[:3], float(axis_angle.angle)]
    assert np.array_equal(actual, expected.to_np())


# %% the variables of the angles


def test_a_rotation_by_a_variable_has_that_variable():
    yaw = sm.FloatVariable(name="yaw")

    rotation = RotationMatrix.from_rpy(roll=0.3, yaw=yaw)

    assert rotation.free_variables() == [yaw]
    assert rotation.axis_angle.angle.free_variables() == [yaw]
