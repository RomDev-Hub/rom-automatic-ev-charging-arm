"""Simulated 6-DOF compliant contact dynamics (ADR 0004: SIM adapter only)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
Vec6 = tuple[float, float, float, float, float, float]


@dataclass(frozen=True, slots=True)
class ImpedanceGains:
    """6-DOF virtual mass-damper-spring parameters `[fx, fy, fz, tx, ty, tz]`."""

    mass: Vec6 = (4.0, 4.0, 6.0, 0.25, 0.25, 0.5)
    stiffness: Vec6 = (4000.0, 4000.0, 16000.0, 60.0, 60.0, 400.0)
    damping: Vec6 = (266.0, 266.0, 650.0, 8.2, 8.2, 30.0)
    max_trans_offset_m: float = 0.025
    max_rot_offset_rad: float = 0.08

    def __post_init__(self) -> None:
        if any(m <= 0.0 for m in self.mass):
            raise ValueError("All virtual mass components must be strictly positive.")
        if any(k < 0.0 for k in self.stiffness) or any(d < 0.0 for d in self.damping):
            raise ValueError("Stiffness and damping values must be non-negative.")
        if self.max_trans_offset_m <= 0.0 or self.max_rot_offset_rad <= 0.0:
            raise ValueError("Compliance clamp limits must be strictly positive.")


def _axis_angle_to_rot(rotvec: FloatArray) -> FloatArray:
    angle = float(np.linalg.norm(rotvec))
    if angle <= 1e-9:
        return np.eye(3, dtype=np.float64)
    u = rotvec / angle
    k_mat = np.array(
        [
            [0.0, -float(u[2]), float(u[1])],
            [float(u[2]), 0.0, -float(u[0])],
            [-float(u[1]), float(u[0]), 0.0],
        ],
        dtype=np.float64,
    )
    return (
        np.eye(3, dtype=np.float64)
        + math.sin(angle) * k_mat
        + (1.0 - math.cos(angle)) * (k_mat @ k_mat)
    )


class SecondOrderImpedance:
    """A-stable backward-Euler 6-DOF admittance filter for the SIM adapter.

    Integrates `M * a + D * v + K * x = wrench_err` implicitly at step `dt`,
    zeroing outward velocity on saturation (anti-windup) and rotating connector-
    frame contact wrenches into the commanded tool pose frame.
    """

    AXIAL_FORCE_PUSH_DAMPING: float = 900.0

    def __init__(self, gains: ImpedanceGains | None = None) -> None:
        self.gains: ImpedanceGains = gains if gains is not None else ImpedanceGains()
        self._m = np.array(self.gains.mass, dtype=np.float64)
        self._k = np.array(self.gains.stiffness, dtype=np.float64)
        self._d = np.array(self.gains.damping, dtype=np.float64)
        self._limits = np.array(
            [self.gains.max_trans_offset_m] * 3 + [self.gains.max_rot_offset_rad] * 3,
            dtype=np.float64,
        )
        self.offset: FloatArray = np.zeros(6, dtype=np.float64)
        self.velocity: FloatArray = np.zeros(6, dtype=np.float64)

    def reset(self) -> None:
        """Zero compliant displacement and velocity states."""
        self.offset = np.zeros(6, dtype=np.float64)
        self.velocity = np.zeros(6, dtype=np.float64)

    def step(
        self,
        wrench_err: Sequence[float] | FloatArray,
        dt: float,
        *,
        axial_force_push: bool = False,
    ) -> FloatArray:
        """Advance the 6-DOF admittance state by `dt` seconds and return `offset`.

        When `axial_force_push` is True, axial stiffness `K_z` is zeroed and
        axial damping is raised to `>= 900 N*s/m` so constant force pushing
        advances to seat depth without fighting a virtual spring.
        """
        if dt <= 0.0:
            raise ValueError(f"Timestep dt must be positive, got {dt}")
        f_err = np.asarray(wrench_err, dtype=np.float64).reshape(6)

        k_eff = self._k.copy()
        d_eff = self._d.copy()
        if axial_force_push:
            k_eff[2] = 0.0
            d_eff[2] = max(float(d_eff[2]), self.AXIAL_FORCE_PUSH_DAMPING)

        denom = self._m + dt * d_eff + (dt * dt) * k_eff
        v_next = (self._m * self.velocity + dt * (f_err - k_eff * self.offset)) / denom
        x_raw = self.offset + dt * v_next
        x_clamped = np.clip(x_raw, -self._limits, self._limits)

        # Prevent velocity windup when pressing against saturation limits.
        saturated_hi = (x_raw > self._limits) & (v_next > 0.0)
        saturated_lo = (x_raw < -self._limits) & (v_next < 0.0)
        v_next = np.where(saturated_hi | saturated_lo, 0.0, v_next)

        self.velocity = v_next
        self.offset = x_clamped
        return self.offset.copy()

    def apply_to_pose(
        self,
        cmd_pose: FloatArray,
        wrench_conn: Sequence[float] | FloatArray,
        dt: float,
        *,
        conn_pose: FloatArray | None = None,
        axial_force_setpoint_n: float = 0.0,
    ) -> FloatArray:
        """Rotate `wrench_conn` into `cmd_pose` frame, step impedance, apply offset.

        When `conn_pose` is provided, `wrench_conn` expressed in the connector
        frame is mapped into the command frame via `R_cmd.T @ R_conn`. When
        `axial_force_setpoint_n > 0.5`, axial stiffness `K_z` is released and
        the axial drive combines the setpoint with measured axial reaction force.
        """
        t_cmd = np.asarray(cmd_pose, dtype=np.float64).reshape(4, 4)
        w = np.asarray(wrench_conn, dtype=np.float64).reshape(6)
        if conn_pose is not None:
            t_conn = np.asarray(conn_pose, dtype=np.float64).reshape(4, 4)
            r_rel = t_cmd[:3, :3].T @ t_conn[:3, :3]
            w_cmd = np.concatenate([r_rel @ w[:3], r_rel @ w[3:]])
        else:
            w_cmd = w.copy()

        force_push = axial_force_setpoint_n > 0.5
        if force_push:
            w_cmd[2] = float(axial_force_setpoint_n) + float(w_cmd[2])

        dx = self.step(w_cmd, dt, axial_force_push=force_push)
        t_comp = np.eye(4, dtype=np.float64)
        t_comp[:3, :3] = _axis_angle_to_rot(dx[3:])
        t_comp[:3, 3] = dx[:3]
        return t_cmd @ t_comp


__all__ = ["ImpedanceGains", "SecondOrderImpedance"]
