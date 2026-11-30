"""EV vehicle/connector catalogs and SE(3) vehicle-body-to-world frame transforms."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

import numpy as np
from numpy.typing import NDArray

from robot_core.defaults.vehicles import read_catalog_text

PortSide = Literal["left", "right", "front", "rear"]
FloatArray = NDArray[np.float64]

_SIDE_NORMALS: dict[str, tuple[float, float, float]] = {
    "left": (0.0, 1.0, 0.0),
    "right": (0.0, -1.0, 0.0),
    "front": (1.0, 0.0, 0.0),
    "rear": (-1.0, 0.0, 0.0),
}


@dataclass(frozen=True, slots=True)
class ConnectorSpec:
    """Electrical and mechanical alignment specification of an EV inlet standard."""

    code: str
    label: str
    current: str
    max_kw: float
    shape: str
    pins: int
    outline_mm: tuple[float, float]
    insert_depth_mm: float
    align_tol_mm: float
    align_tol_deg: float
    region: str
    color: str
    modeled: bool = False
    data_origin: str = "estimated"


@dataclass(frozen=True, slots=True)
class VehicleSpec:
    """EV dimensional profile and charging inlet pose in the vehicle body frame."""

    key: str
    brand: str
    model: str
    vehicle_class: str
    dims_m: tuple[float, float, float]
    port_body_m: tuple[float, float, float]
    port_side: PortSide
    connector: str
    ac_connector: str
    battery_kwh: float = 80.0
    max_charge_kw: float = 150.0
    data_origin: str = "estimated"
    serviceable: bool = True

    @property
    def full_name(self) -> str:
        """Human-readable display name combining brand and model."""
        return f"{self.brand} {self.model}"


def _read_catalog_payload() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(read_catalog_text()))


def _tuple2_float(raw: Any) -> tuple[float, float]:
    seq = cast(Sequence[float], raw)
    if len(seq) != 2:
        raise ValueError(f"Expected 2-element sequence, got length {len(seq)}")
    return (float(seq[0]), float(seq[1]))


def _tuple3_float(raw: Any) -> tuple[float, float, float]:
    seq = cast(Sequence[float], raw)
    if len(seq) != 3:
        raise ValueError(f"Expected 3-element sequence, got length {len(seq)}")
    return (float(seq[0]), float(seq[1]), float(seq[2]))


def _parse_port_side(value: str) -> PortSide:
    if value == "left":
        return "left"
    if value == "right":
        return "right"
    if value == "front":
        return "front"
    if value == "rear":
        return "rear"
    raise ValueError(f"Unsupported port_side {value!r}")


def load_connector_catalog() -> dict[str, ConnectorSpec]:
    """Load the packaged charging connector specifications keyed by standard code."""
    payload = _read_catalog_payload()
    raw_connectors = cast(dict[str, dict[str, Any]], payload["connectors"])
    out: dict[str, ConnectorSpec] = {}
    for code, item in raw_connectors.items():
        out[code] = ConnectorSpec(
            code=code,
            label=str(item["label"]),
            current=str(item["current"]),
            max_kw=float(item["max_kw"]),
            shape=str(item["shape"]),
            pins=int(item["pins"]),
            outline_mm=_tuple2_float(item["outline_mm"]),
            insert_depth_mm=float(item["insert_depth_mm"]),
            align_tol_mm=float(item["align_tol_mm"]),
            align_tol_deg=float(item["align_tol_deg"]),
            region=str(item["region"]),
            color=str(item["color"]),
            modeled=bool(item.get("modeled", False)),
            data_origin=str(item.get("data_origin", "estimated")),
        )
    return out


def load_vehicle_catalog() -> dict[str, VehicleSpec]:
    """Load the packaged EV vehicle profiles keyed by `<brand>/<model>`."""
    payload = _read_catalog_payload()
    raw_vehicles = cast(dict[str, dict[str, Any]], payload["vehicles"])
    out: dict[str, VehicleSpec] = {}
    for key, item in raw_vehicles.items():
        out[key] = VehicleSpec(
            key=key,
            brand=str(item["brand"]),
            model=str(item["model"]),
            vehicle_class=str(item["class"]),
            dims_m=_tuple3_float(item["dims"]),
            port_body_m=_tuple3_float(item["port"]),
            port_side=_parse_port_side(str(item["port_side"])),
            connector=str(item["connector"]),
            ac_connector=str(item["ac"]),
            battery_kwh=float(item.get("battery_kwh", 80.0)),
            max_charge_kw=float(item.get("max_charge_kw", 150.0)),
            data_origin=str(item.get("data_origin", "estimated")),
            serviceable=bool(item.get("serviceable", True)),
        )
    return out


def _attitude_matrix(pitch_rad: float, roll_rad: float) -> FloatArray:
    """Return suspension pitch/roll rotation `Ry(-pitch) @ Rx(roll)` in body frame."""
    cp, sp = math.cos(pitch_rad), math.sin(pitch_rad)
    cr, sr = math.cos(roll_rad), math.sin(roll_rad)
    ry = np.array(
        [[cp, 0.0, -sp], [0.0, 1.0, 0.0], [sp, 0.0, cp]],
        dtype=np.float64,
    )
    rx = np.array(
        [[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]],
        dtype=np.float64,
    )
    return ry @ rx


def _rotation_z(yaw_rad: float) -> FloatArray:
    cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)
    return np.array(
        [[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )


def body_to_world(
    xyz_body: Sequence[float] | FloatArray,
    center_xy: Sequence[float] | FloatArray,
    yaw_rad: float,
    pitch_rad: float = 0.0,
    roll_rad: float = 0.0,
    pivot_z: float = 0.35,
) -> FloatArray:
    """Transform a vehicle-body point `(x, y, z)` to world coordinates.

    Suspension pitch and roll pivot about `(0, 0, pivot_z)` in the body frame
    before planar yaw rotation and translation by `center_xy`.
    """
    pt = np.asarray(xyz_body, dtype=np.float64).reshape(3)
    cx, cy_pos = float(center_xy[0]), float(center_xy[1])
    local = np.array([pt[0], pt[1], pt[2] - pivot_z], dtype=np.float64)
    if pitch_rad != 0.0 or roll_rad != 0.0:
        local = _attitude_matrix(pitch_rad, roll_rad) @ local
    world_xy_rot = _rotation_z(yaw_rad) @ np.array(
        [local[0], local[1], local[2] + pivot_z],
        dtype=np.float64,
    )
    return np.array(
        [cx + world_xy_rot[0], cy_pos + world_xy_rot[1], world_xy_rot[2]],
        dtype=np.float64,
    )


def outward_normal(
    port_side: str,
    yaw_rad: float,
    pitch_rad: float = 0.0,
    roll_rad: float = 0.0,
) -> FloatArray:
    """Return the unit outward surface normal of the charging port in world frame."""
    if port_side not in _SIDE_NORMALS:
        raise ValueError(f"Unsupported port_side {port_side!r}")
    n_body = np.array(_SIDE_NORMALS[port_side], dtype=np.float64)
    rot = _rotation_z(yaw_rad) @ _attitude_matrix(pitch_rad, roll_rad)
    n_world = rot @ n_body
    norm = float(np.linalg.norm(n_world))
    return n_world / max(1e-12, norm)


def vehicle_up(
    yaw_rad: float,
    pitch_rad: float = 0.0,
    roll_rad: float = 0.0,
) -> FloatArray:
    """Return the vehicle roof-up unit vector `[0, 0, 1]_body` in world frame."""
    rot = _rotation_z(yaw_rad) @ _attitude_matrix(pitch_rad, roll_rad)
    up_world = rot @ np.array([0.0, 0.0, 1.0], dtype=np.float64)
    norm = float(np.linalg.norm(up_world))
    return up_world / max(1e-12, norm)


def frame_from_point_normal(
    point: Sequence[float] | FloatArray,
    normal: Sequence[float] | FloatArray,
    up: Sequence[float] | FloatArray = (0.0, 0.0, 1.0),
) -> FloatArray:
    """Build a right-handed 4x4 SE(3) port frame with `+Z` along `normal`.

    Convention: for vehicle charging inlets, `+Z` points **into** the car body
    (insertion axis) and `+X = normalize(up x z)` stays aligned with the body side
    plane so rolled/pitched vehicles keep connector keying aligned.
    """
    p = np.asarray(point, dtype=np.float64).reshape(3)
    z = np.asarray(normal, dtype=np.float64).reshape(3)
    z_norm = float(np.linalg.norm(z))
    if z_norm <= 1e-12:
        raise ValueError("Normal vector must be non-zero.")
    z = z / z_norm

    up_vec = np.asarray(up, dtype=np.float64).reshape(3)
    x = np.cross(up_vec, z)
    x_norm = float(np.linalg.norm(x))
    if x_norm <= 1e-6:
        fallback = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        if abs(float(np.dot(fallback, z))) > 0.9:
            fallback = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        x = np.cross(fallback, z)
        x_norm = float(np.linalg.norm(x))
    x = x / x_norm
    y = np.cross(z, x)
    y = y / max(1e-12, float(np.linalg.norm(y)))

    frame = np.eye(4, dtype=np.float64)
    frame[:3, 0] = x
    frame[:3, 1] = y
    frame[:3, 2] = z
    frame[:3, 3] = p
    return frame


def port_target_frame(
    spec: VehicleSpec,
    center_xy: Sequence[float] | FloatArray,
    yaw_rad: float,
    pitch_rad: float = 0.0,
    roll_rad: float = 0.0,
    pivot_z: float = 0.35,
) -> FloatArray:
    """Compute the 4x4 world SE(3) port insertion frame for a parked vehicle.

    Returns `T_world_port` where `+Z` points into the inlet (`-outward_normal`)
    and `vehicle_up` preserves inlet keying under vehicle pitch and roll.
    """
    pos_world = body_to_world(
        spec.port_body_m,
        center_xy,
        yaw_rad,
        pitch_rad=pitch_rad,
        roll_rad=roll_rad,
        pivot_z=pivot_z,
    )
    n_out = outward_normal(
        spec.port_side,
        yaw_rad,
        pitch_rad=pitch_rad,
        roll_rad=roll_rad,
    )
    up_world = vehicle_up(yaw_rad, pitch_rad=pitch_rad, roll_rad=roll_rad)
    return frame_from_point_normal(pos_world, -n_out, up=up_world)


def rear_offset_port_spheres(
    spheres_xyzr: Sequence[Sequence[float]] | FloatArray,
    port_point: Sequence[float] | FloatArray,
    outward_norm: Sequence[float] | FloatArray,
    *,
    gate_radius_m: float = 0.22,
    setback_m: float = 0.12,
) -> FloatArray:
    """Shift near-port vehicle keepout spheres inward instead of dropping them.

    Preserves rear fender collision clearance while clearing the socket pocket
    along `-outward_norm` for insertion approach.
    """
    arr = np.asarray(spheres_xyzr, dtype=np.float64).reshape(-1, 4).copy()
    if arr.size == 0:
        return arr
    port_p = np.asarray(port_point, dtype=np.float64).reshape(3)
    n_raw = np.asarray(outward_norm, dtype=np.float64).reshape(3)
    n_len = float(np.linalg.norm(n_raw))
    if n_len <= 1e-12:
        raise ValueError("outward_norm must have non-zero norm.")
    n_unit = n_raw / n_len

    for i in range(arr.shape[0]):
        if float(np.linalg.norm(arr[i, :3] - port_p)) <= float(gate_radius_m):
            arr[i, :3] = arr[i, :3] - float(setback_m) * n_unit
    return arr


__all__ = [
    "ConnectorSpec",
    "PortSide",
    "VehicleSpec",
    "body_to_world",
    "frame_from_point_normal",
    "load_connector_catalog",
    "load_vehicle_catalog",
    "outward_normal",
    "port_target_frame",
    "rear_offset_port_spheres",
    "vehicle_up",
]
