"""Simulated adapters: ports served from in-memory models, no device involved."""

from robot_core.adapters.sim.arm import SimArm
from robot_core.adapters.sim.compliance import ImpedanceGains, SecondOrderImpedance
from robot_core.adapters.sim.faults import (
    SIM_FAULT_CATALOG,
    ActiveSimFault,
    SimFaultManager,
    SimFaultSpec,
)

__all__ = [
    "SIM_FAULT_CATALOG",
    "ActiveSimFault",
    "ImpedanceGains",
    "SecondOrderImpedance",
    "SimArm",
    "SimFaultManager",
    "SimFaultSpec",
]
