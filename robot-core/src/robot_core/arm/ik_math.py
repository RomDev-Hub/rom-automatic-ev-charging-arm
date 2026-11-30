"""Arm IK step limiting and characteristic-length Jacobian conditioning (REQ-ARM-020)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True, kw_only=True)
class RayBoxStep:
    """Result of a uniformly scaled ray-box joint step.

    Attributes:
        next_q_rad: Clamped joint target preserving the Cartesian step direction.
        scale: Combined uniform scale factor in `[0, 1]` applied to `dq_rad`.
        clamped_ratio: Fraction `[0, 1]` by which joint limits shortened the step.
        saturated: Whether any joint limit shortened the requested step.
    """

    next_q_rad: tuple[float, ...]
    scale: float
    clamped_ratio: float
    saturated: bool


def ray_box_scale_step(
    q_rad: Sequence[float] | FloatArray,
    dq_rad: Sequence[float] | FloatArray,
    q_min_rad: Sequence[float] | FloatArray,
    q_max_rad: Sequence[float] | FloatArray,
    *,
    max_step_rad: float = 0.15,
) -> RayBoxStep:
    """Scale `dq_rad` uniformly to respect `max_step_rad` and joint box bounds.

    Instead of clipping each joint independently (which bends Cartesian motion),
    every joint is scaled by a common scalar `s in [0, 1]` along the ray `dq_rad`
    so `q_rad + s * dq_rad` stays inside `[q_min_rad, q_max_rad]`.
    """
    q = np.asarray(q_rad, dtype=np.float64).reshape(-1)
    dq = np.asarray(dq_rad, dtype=np.float64).reshape(-1)
    lo = np.asarray(q_min_rad, dtype=np.float64).reshape(-1)
    hi = np.asarray(q_max_rad, dtype=np.float64).reshape(-1)

    n = q.size
    if n == 0 or dq.size != n or lo.size != n or hi.size != n:
        raise ValueError("Joint arrays must be non-empty and have matching lengths.")
    if not (
        np.all(np.isfinite(q))
        and np.all(np.isfinite(dq))
        and np.all(np.isfinite(lo))
        and np.all(np.isfinite(hi))
    ):
        raise ValueError("Joint arrays must contain finite values.")
    if np.any(lo > hi):
        raise ValueError("Lower joint bounds must not exceed upper joint bounds.")
    if not math.isfinite(max_step_rad) or max_step_rad <= 0.0:
        raise ValueError(
            f"max_step_rad must be positive and finite, got {max_step_rad}"
        )

    max_abs = float(np.max(np.abs(dq)))
    mag_scale = min(1.0, max_step_rad / max_abs) if max_abs > 1e-12 else 1.0
    step = dq * mag_scale

    box_scale = 1.0
    for q_i, d_i, lo_i, hi_i in zip(q, step, lo, hi, strict=True):
        if d_i > 1e-15:
            box_scale = min(box_scale, max(0.0, float(hi_i - q_i) / float(d_i)))
        elif d_i < -1e-15:
            box_scale = min(box_scale, max(0.0, float(lo_i - q_i) / float(d_i)))

    total_scale = mag_scale * box_scale
    next_q = np.clip(q + total_scale * dq, lo, hi)
    saturated = box_scale < 1.0 - 1e-12
    return RayBoxStep(
        next_q_rad=tuple(float(v) for v in next_q),
        scale=float(total_scale),
        clamped_ratio=float(max(0.0, min(1.0, 1.0 - box_scale))),
        saturated=saturated,
    )


def characteristic_condition_number(
    jacobian_6xn: Sequence[Sequence[float]] | FloatArray,
    *,
    characteristic_length_m: float = 0.38,
) -> float:
    """Compute dimensionally balanced Jacobian condition number using `L_char`.

    Angular velocity rows (3..5, rad/s) are scaled by `characteristic_length_m`
    (m) so all 6 rows have consistent linear units before SVD conditioning.
    """
    if not math.isfinite(characteristic_length_m) or characteristic_length_m <= 0.0:
        raise ValueError(
            "characteristic_length_m must be positive and finite, got "
            f"{characteristic_length_m}"
        )
    jac = np.asarray(jacobian_6xn, dtype=np.float64)
    if jac.ndim != 2 or jac.shape[0] != 6 or jac.shape[1] == 0:
        raise ValueError(f"Expected 6xN Jacobian with N >= 1, got shape {jac.shape}")
    if not np.all(np.isfinite(jac)):
        raise ValueError("Jacobian must contain finite values.")

    balanced = jac.copy()
    balanced[3:6, :] *= characteristic_length_m
    singular_values = np.linalg.svd(balanced, compute_uv=False)
    s_min = float(singular_values[-1])
    if s_min <= 1e-12:
        return 1e12
    return float(singular_values[0]) / s_min


__all__ = [
    "RayBoxStep",
    "characteristic_condition_number",
    "ray_box_scale_step",
]
