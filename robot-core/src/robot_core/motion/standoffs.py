"""Phase standoff schedule, flange target poses, and Archimedes spiral parameters."""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

# Per-phase port normal standoffs (m), from docs/requirements/mission-motion-arm.md.
PHASE_STANDOFF_M: MappingProxyType[str, float] = MappingProxyType(
    {
        "S7_ARM_TRANSIT": 0.32,
        "S8_PORT_SEARCH": 0.24,
        "S9_PORT_REFINE": 0.16,
        "S10_ALIGN": 0.08,
        "S11_INSERT": 0.015,
        "S12_SEAT_VERIFY": 0.0,
        "S13_LOCK": 0.0,
        "S14_HANDSHAKE": 0.0,
        "S15_CHARGING": 0.0,
        "S16_STOPPING": 0.0,
        "S17_UNLOCK_WAIT": 0.0,
        "S18_EXTRACT": 0.18,
        "ABORT_UNPLUG": 0.18,
        "S19_RETRACT_STOW": 0.32,
        "ABORT_RETRACT": 0.32,
        "RETRY_INSERT": 0.05,
        "RETRY_SEARCH": 0.26,
    }
)


def flange_target_pose(
    port_pose_world: FloatArray,
    standoff_m: float,
    tool_length_m: float,
) -> FloatArray:
    """Compute the world `tool0` flange pose for a phase `standoff_m` (REQ-MOT-002).

    `port_pose_world` follows the inlet convention (`+Z` pointing into the inlet).
    Backing off along `-port_z` by `standoff_m + tool_length_m` positions the
    tool tip at `standoff_m` in front of the socket along the inward axis.
    """
    t_port = np.asarray(port_pose_world, dtype=np.float64).reshape(4, 4)
    z_axis = t_port[:3, 2]
    z_norm = float(np.linalg.norm(z_axis))
    if z_norm <= 1e-12:
        raise ValueError("port_pose_world Z axis must be non-zero.")
    z_unit = z_axis / z_norm
    offset = (float(standoff_m) + float(tool_length_m)) * z_unit

    flange = np.eye(4, dtype=np.float64)
    flange[:3, :3] = t_port[:3, :3]
    flange[:3, 3] = t_port[:3, 3] - offset
    return flange


@dataclass(frozen=True, slots=True, kw_only=True)
class ArchimedesSpiralSpec:
    """Bounded Archimedes spiral parameters for controller force mode (REQ-MOT-008)."""

    radial_pitch_m_per_rad: float = 0.0016
    angular_speed_rad_s: float = 3.0
    max_radius_m: float = 0.012

    def offset_xy(self, elapsed_s: float) -> tuple[float, float]:
        """Return bounded `(dx_m, dy_m)` in the port XY plane with oscillating sweep."""
        if (
            self.radial_pitch_m_per_rad <= 0.0
            or self.angular_speed_rad_s <= 0.0
            or self.max_radius_m <= 0.0
        ):
            return (0.0, 0.0)
        t = max(0.0, float(elapsed_s))
        theta = self.angular_speed_rad_s * t
        half_span = self.max_radius_m
        raw_r = self.radial_pitch_m_per_rad * theta
        # Reflect cleanly between 0 -> max_radius_m -> 0 across successive sweeps.
        cycle = raw_r % (2.0 * half_span)
        radius = cycle if cycle <= half_span else (2.0 * half_span - cycle)
        return (radius * math.cos(theta), radius * math.sin(theta))


__all__ = [
    "PHASE_STANDOFF_M",
    "ArchimedesSpiralSpec",
    "flange_target_pose",
]
