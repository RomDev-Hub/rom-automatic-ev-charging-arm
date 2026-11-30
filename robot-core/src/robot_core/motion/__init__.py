"""Segment standoffs, spiral search parameters, and 7th-axis rail selection."""

from __future__ import annotations

from robot_core.motion.rail import (
    DEFAULT_STANDOFF_CHAIN_M,
    MAX_BRANCH_JUMP_RAD,
    SPEC_RAIL_OFFSETS_M,
    IKStepSolver,
    RailEvaluator,
    select_optimal_rail,
)
from robot_core.motion.standoffs import (
    PHASE_STANDOFF_M,
    ArchimedesSpiralSpec,
    flange_target_pose,
)

__all__ = [
    "DEFAULT_STANDOFF_CHAIN_M",
    "MAX_BRANCH_JUMP_RAD",
    "PHASE_STANDOFF_M",
    "SPEC_RAIL_OFFSETS_M",
    "ArchimedesSpiralSpec",
    "IKStepSolver",
    "RailEvaluator",
    "flange_target_pose",
    "select_optimal_rail",
]
