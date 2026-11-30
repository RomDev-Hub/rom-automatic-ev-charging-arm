"""Telemetry snapshot, the payload of telemetrySnapshot in contracts/asyncapi.yaml.

Blocks without a source yet (session, lot, motion, devices, perception and health)
are reported unavailable (REQ-GW-017) until the module that owns them provides them.
"""

import math
from collections.abc import Callable
from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_serializer

from robot_core.adapters.sim.faults import SimFaultManager
from robot_core.gateway.problems import ProblemCode, ProblemError, problem_responses
from robot_core.gateway.sessions import SessionStore
from robot_core.mission.machine import (
    ChecklistItem,
    MissionMachine,
    Phase,
    SupervisionLevel,
    Transition,
)

BLOCK_UNAVAILABLE = "err.telemetry.block_unavailable"


def _finite_or_none(value: float | None) -> float | None:
    """Convert non-finite measurements to None so JSON telemetry stays RFC-valid."""
    if value is None:
        return None
    val = float(value)
    return val if math.isfinite(val) else None


class PhaseNote(BaseModel):
    """Reason code and parameters of the latest phase change."""

    code: str
    params: dict[str, Any]


class PhaseBlock(BaseModel):
    """Current phase and the latest phase change (REQ-MIS-004)."""

    phase: Phase
    previous: Phase
    expected_next: Phase | None
    since_s: float = Field(
        ge=0, description="Time in the current phase (s), on the monotonic clock."
    )
    note: PhaseNote


class SafeHoldBlock(BaseModel):
    """SAFE_HOLD status and checklist evaluation results (REQ-MIS-016)."""

    active: bool
    reason: str | None = None
    passed: list[str]
    failed: list[str]
    acknowledged: bool
    connector_in_inlet: bool
    connector_reason: str | None = None


class SupervisionBlock(BaseModel):
    """Supervision level and measured spatial clearances (REQ-MIS-073)."""

    level: SupervisionLevel
    speed_factor: float = Field(ge=0.0, le=1.0)
    code: str | None = None
    params: dict[str, Any] | None = None
    person_clearance_m: float | None = None
    body_clearance_m: float | None = None

    @model_serializer(mode="wrap")
    def _serialize(self, handler: Any) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        if self.code is None:
            data.pop("code", None)
        if self.params is None:
            data.pop("params", None)
        return data


class SimFaultEntry(BaseModel):
    """One active SIL fault entry (REQ-SIM-016)."""

    fault: str
    name: str
    code: str
    remaining_s: float = Field(ge=0.0)


class SimFaultsBlock(BaseModel):
    """Currently active simulated faults; always empty on measured hardware."""

    active: list[SimFaultEntry]


class BuildBlock(BaseModel):
    """Running software version metadata."""

    version: str
    commit: str


class BlockUnavailable(BaseModel):
    """A block that could not be built (REQ-GW-017)."""

    unavailable: Literal[True] = True
    code: str = BLOCK_UNAVAILABLE


class TelemetryData(BaseModel):
    """One telemetry snapshot (REQ-GW-016), alike on /api/ws and over REST."""

    data_origin: Literal["measured", "simulated"]
    phase: PhaseBlock | BlockUnavailable
    safe_hold: SafeHoldBlock | BlockUnavailable
    supervision: SupervisionBlock | BlockUnavailable
    session: BlockUnavailable
    lot: BlockUnavailable
    motion: BlockUnavailable
    devices: BlockUnavailable
    perception: BlockUnavailable
    sim_faults: SimFaultsBlock | BlockUnavailable
    health: BlockUnavailable
    build: BuildBlock | BlockUnavailable


_UNAVAILABLE_BLOCKS = tuple(
    name
    for name, field in TelemetryData.model_fields.items()
    if field.annotation is BlockUnavailable
)


def _supervision_code(
    machine: MissionMachine,
) -> tuple[str | None, dict[str, Any] | None]:
    level = machine.supervision_level
    if level is SupervisionLevel.OK:
        return (None, None)
    if level is SupervisionLevel.ESTOP:
        return ("supervision.estop_hardware", {})
    if level is SupervisionLevel.HOLD:
        if machine.phase is Phase.HUMAN_PRESENT_PAUSE:
            return ("supervision.person_in_stop_zone", {})
        return ("supervision.hold", {})
    if machine.phase is Phase.SAFE_STOP:
        return ("supervision.stop_command", {})
    return ("supervision.progress_latched", {})


def build_snapshot(
    machine: MissionMachine,
    latest: Transition,
    *,
    data_origin: Literal["measured", "simulated"] = "simulated",
    fault_manager: SimFaultManager | None = None,
    person_clearance_m: float | None = None,
    body_clearance_m: float | None = None,
    build_version: str = "0.1.0",
    build_commit: str = "dev",
) -> TelemetryData:
    """Build a JSON-clean telemetry snapshot from runtime state."""
    phase = PhaseBlock(
        phase=machine.phase,
        previous=latest.previous,
        expected_next=machine.expected_next,
        since_s=max(0.0, _finite_or_none(machine.time_in_phase_s) or 0.0),
        note=PhaseNote(code=latest.code, params=dict(latest.params)),
    )
    failing_set = set(machine.failing_checks)
    if machine.phase is Phase.SAFE_HOLD:
        passed = [item.value for item in machine.passing_checks]
        failed = [item.value for item in machine.failing_checks]
    else:
        passed = [item.value for item in ChecklistItem if item not in failing_set]
        failed = [item.value for item in machine.failing_checks]

    safe_hold = SafeHoldBlock(
        active=machine.phase is Phase.SAFE_HOLD,
        reason=machine.hold_reason,
        passed=passed,
        failed=failed,
        acknowledged=machine.acknowledged,
        connector_in_inlet=machine.connector_in_inlet,
        connector_reason=machine.connector_reason,
    )
    sup_code, sup_params = _supervision_code(machine)
    supervision = SupervisionBlock(
        level=machine.supervision_level,
        speed_factor=_finite_or_none(machine.speed_factor) or 0.0,
        code=sup_code,
        params=sup_params,
        person_clearance_m=_finite_or_none(person_clearance_m),
        body_clearance_m=_finite_or_none(body_clearance_m),
    )
    if data_origin == "simulated" and fault_manager is not None:
        sim_faults = SimFaultsBlock(
            active=[
                SimFaultEntry(
                    fault=entry.fault,
                    name=entry.name,
                    code=entry.code,
                    remaining_s=_finite_or_none(entry.remaining_s) or 0.0,
                )
                for entry in fault_manager.active_faults()
            ]
        )
    else:
        sim_faults = SimFaultsBlock(active=[])

    build = BuildBlock(version=build_version, commit=build_commit)
    return TelemetryData.model_validate(
        {
            "data_origin": data_origin,
            "phase": phase,
            "safe_hold": safe_hold,
            "supervision": supervision,
            "sim_faults": sim_faults,
            "build": build,
            **dict.fromkeys(_UNAVAILABLE_BLOCKS, BlockUnavailable()),
        }
    )


def telemetry_routes(
    latest_snapshot: Callable[[], TelemetryData | None], sessions: SessionStore
) -> APIRouter:
    router = APIRouter(dependencies=[Depends(sessions)])

    @router.get(
        "/api/telemetry",
        responses=problem_responses(ProblemCode.AUTH_REQUIRED, ProblemCode.NOT_READY),
    )
    async def read_telemetry() -> TelemetryData:
        """The latest telemetry snapshot, as pushed on /api/ws (REQ-GW-019)."""
        snapshot = latest_snapshot()
        if snapshot is None:
            raise ProblemError(ProblemCode.NOT_READY)
        return snapshot

    return router
