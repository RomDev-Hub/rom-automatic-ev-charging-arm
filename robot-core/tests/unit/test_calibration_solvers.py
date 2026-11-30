"""Unit tests for the rotation maths of `robot_core.calibration.solvers`."""

from __future__ import annotations

import math

import numpy as np
import pytest

from robot_core.calibration import se3_exp, se3_log


@pytest.mark.parametrize(
    "axis", [(1.0, 1.0, 0.0), (1.0, 2.0, 3.0), (0.0, -1.0, 1.0), (0.0, 0.0, 1.0)]
)
@pytest.mark.parametrize("theta", [math.pi - 5e-4, math.pi - 1e-6, math.pi])
def test_se3_log_inverts_se3_exp_near_pi_for_any_axis(
    axis: tuple[float, float, float], theta: float
) -> None:
    """A rotation within 1e-3 rad of 180 degrees round-trips about any axis."""
    u = np.asarray(axis, dtype=np.float64)
    u = u / np.linalg.norm(u)
    pose = se3_exp([0.1, -0.2, 0.3, *(u * theta)])
    again = se3_exp(se3_log(pose))
    assert np.allclose(again, pose, atol=1e-9)
