"""EV charging perception domain models, transforms, UQ gate, and EKF."""

from __future__ import annotations

from robot_core.perception.fusion import (
    PortEstimate,
    PortPoseEKF,
    Ray3D,
    UQAssessment,
    UQVerdict,
    evaluate_uq_gate,
    triangulate_rays,
)
from robot_core.perception.vehicles import (
    ConnectorSpec,
    PortSide,
    VehicleSpec,
    body_to_world,
    frame_from_point_normal,
    load_connector_catalog,
    load_vehicle_catalog,
    outward_normal,
    port_target_frame,
    rear_offset_port_spheres,
    vehicle_up,
)

__all__ = [
    "ConnectorSpec",
    "PortEstimate",
    "PortPoseEKF",
    "PortSide",
    "Ray3D",
    "UQAssessment",
    "UQVerdict",
    "VehicleSpec",
    "body_to_world",
    "evaluate_uq_gate",
    "frame_from_point_normal",
    "load_connector_catalog",
    "load_vehicle_catalog",
    "outward_normal",
    "port_target_frame",
    "rear_offset_port_spheres",
    "triangulate_rays",
    "vehicle_up",
]
