"""Supervision runtime: mission machine, simulated arm, faults and power-loss journal."""

import asyncio
import logging
import time
import uuid
from collections.abc import Callable, Mapping
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from robot_core.adapters.sim.arm import SimArm
from robot_core.adapters.sim.faults import SimFaultManager, SimFaultSpec
from robot_core.arm.kinematics import Kinematics, KinematicsUnavailableError
from robot_core.arm.model import load_preset
from robot_core.gateway.events import EventHub
from robot_core.gateway.problems import ProblemCode, ProblemError
from robot_core.gateway.telemetry import TelemetryData, build_snapshot
from robot_core.mission.machine import ChecklistItem, MissionMachine, Transition
from robot_core.mission.supervisor import Supervisor
from robot_core.recording.journal import (
    DEFAULT_JOURNAL_NAME,
    BootTrace,
    PowerLossJournal,
)

logger = logging.getLogger(__name__)

SUPERVISION_PERIOD_S = 0.033  # REQ-MIS-008
TELEMETRY_PERIOD_S = 0.040  # REQ-GW-016
LATE_WARNING_PERIODS = 3  # REQ-MIS-008
TICK_MAX_AGE_S = 1.0  # REQ-GW-023
ARM_MODEL = "ur10e"
# Stow pose of the simulated arm until station configuration declares one.
STOW_POSITION_RAD = (0.0, -1.5708, 2.618, -1.0472, -1.5708, 0.0)
NO_EVIDENCE: Mapping[ChecklistItem, bool | None] = MappingProxyType({})


class HealthCheck(StrEnum):
    """Checks behind /api/health (REQ-GW-023)."""

    SUPERVISION_LOOP = "supervision_loop"
    ARM_PORT = "arm_port"
    KINEMATICS = "kinematics"


def probe_kinematics() -> None:
    """Load the kinematics of the arm model; raises KinematicsUnavailableError."""
    Kinematics(load_preset(ARM_MODEL))


class CoreRuntime:
    """Mission machine and simulated arm, ticked by the supervision loop.

    Building a runtime touches no device, reads no trace and writes no file until
    `start` is awaited (REQ-GW-020, tests/unit/test_import.py). Each phase change
    goes out on `events`, and so does a telemetry snapshot every 40 ms.

    Attributes:
        run_id: Identifier of this run of robot-core (REQ-REC-013).
        latest_telemetry: The latest snapshot pushed; None before `start`.

    Args:
        checklist_evidence: Checks whose sources the supervisor does not read, read
            again on every tick. No source has a port yet, so by default no check
            has data and the machine stays in SAFE_HOLD (REQ-MIS-015).
        kinematics_probe: Loads the kinematics library, raising
            KinematicsUnavailableError where it cannot.
        journal: Power-loss journal; built from `state_dir` when not given.
        state_dir: Directory of the power-loss journal; None keeps no journal.
        data_origin: Whether the adapters are simulated; simulated faults are
            refused unless they are (REQ-SIM-016).
        build_version: Version reported in the build telemetry block.
        build_commit: Commit reported in the build telemetry block.
        require_safe_hold_ack: Leave SAFE_HOLD only after the operator's
            acknowledgement, even after a clean start.
    """

    def __init__(
        self,
        *,
        checklist_evidence: Mapping[ChecklistItem, bool | None] = NO_EVIDENCE,
        kinematics_probe: Callable[[], None] = probe_kinematics,
        journal: PowerLossJournal | None = None,
        state_dir: Path | None = None,
        data_origin: Literal["measured", "simulated"] = "simulated",
        build_version: str = "0.1.0",
        build_commit: str = "dev",
        require_safe_hold_ack: bool = False,
    ) -> None:
        self._checklist_evidence = checklist_evidence
        self._kinematics_probe = kinematics_probe
        if journal is not None:
            self._journal: PowerLossJournal | None = journal
        elif state_dir is not None:
            self._journal = PowerLossJournal(state_dir / DEFAULT_JOURNAL_NAME)
        else:
            self._journal = None
        self._data_origin: Literal["measured", "simulated"] = data_origin
        self._build_version = build_version
        self._build_commit = build_commit
        self._require_safe_hold_ack = require_safe_hold_ack
        self.run_id = str(uuid.uuid7())
        self.events = EventHub(self.run_id)
        self.arm = SimArm(time.monotonic, STOW_POSITION_RAD)
        self.faults = SimFaultManager(time.monotonic)
        self.machine = MissionMachine(require_safe_hold_ack=require_safe_hold_ack)
        self.supervisor = Supervisor(
            self.machine, self.arm, stow_position_rad=STOW_POSITION_RAD
        )
        self.latest_telemetry: TelemetryData | None = None
        self.boot_trace: BootTrace | None = None
        self._kinematics_loaded = False
        self._last_tick_s: float | None = None
        self._latest_transition: Transition | None = None
        self._loops: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        """Read the boot trace, end BOOT, then tick and push telemetry now and on.

        The first tick and the first snapshot come before any request (REQ-GW-022).
        """
        if self._journal is not None:
            trace = self._journal.read_boot_trace()
            self.boot_trace = trace
            if (
                trace.reason.is_warning
                or trace.connector_in_inlet
                or self._require_safe_hold_ack
            ):
                self.machine = MissionMachine(
                    boot_trace=trace,
                    require_safe_hold_ack=self._require_safe_hold_ack,
                )
                self.supervisor = Supervisor(
                    self.machine, self.arm, stow_position_rad=STOW_POSITION_RAD
                )
        try:
            self._kinematics_probe()
            self._kinematics_loaded = True
        except KinematicsUnavailableError as error:
            logger.warning("%s", error)
        self._announce(self.machine.complete_boot())
        self._tick()
        self._publish_telemetry()
        self._loops = [
            _start_loop("supervision loop", SUPERVISION_PERIOD_S, self._tick),
            _start_loop("telemetry", TELEMETRY_PERIOD_S, self._publish_telemetry),
        ]

    async def stop(self) -> None:
        """Stop loops cleanly and flush a clean-shutdown marker to disk if enabled."""
        for loop in self._loops:
            loop.cancel()
        await asyncio.gather(*self._loops, return_exceptions=True)
        if self._journal is not None:
            try:
                self._journal.write_clean_shutdown(
                    phase=self.machine.phase.value,
                    connector_in_inlet=self.machine.connector_in_inlet,
                )
            except OSError as exc:
                logger.warning("Failed to write clean shutdown journal: %s", exc)

    def request_stop(self) -> None:
        """The operator's Stop: the arm stops at once, then SAFE_STOP (REQ-MIS-066)."""
        self._announce(self.supervisor.request_stop())
        self._checkpoint_journal()
        self._refresh_latest_telemetry()

    def request_hold(self) -> None:
        """Operator Hold: stops motion and pauses time-in-phase."""
        self.supervisor.request_hold()
        self._refresh_latest_telemetry()

    def request_resume(self) -> None:
        """Operator Resume: leaves Hold or SAFE_STOP when hardware latch allows."""
        ok, transition, problem_code = self.supervisor.request_resume()
        if not ok:
            raise ProblemError(
                ProblemCode(problem_code or ProblemCode.RESUME_ESTOP_LATCHED)
            )
        self._announce(transition)
        self._checkpoint_journal()
        self._refresh_latest_telemetry()

    def ack_safe_hold(self) -> None:
        """Accept SAFE_HOLD exit once checklist, stow pose, and unplug checks pass."""
        ok, transition, problem_code = self.machine.ack_safe_hold()
        if not ok:
            raise ProblemError(
                ProblemCode(problem_code or ProblemCode.SAFEHOLD_BLOCKED)
            )
        self._announce(transition)
        self._checkpoint_journal()
        self._refresh_latest_telemetry()

    def confirm_connector_out(self) -> None:
        """Confirm operator physically verified the connector is removed from the inlet."""
        ok, problem_code = self.machine.confirm_connector_out()
        if not ok:
            raise ProblemError(
                ProblemCode(problem_code or ProblemCode.SAFEHOLD_NOT_HOLDING)
            )
        self._checkpoint_journal(force=True)
        self._refresh_latest_telemetry()

    def confirm_connector_in(self) -> None:
        """Confirm connector remains plugged; redirect to ABORT_UNPLUG."""
        ok, transition, problem_code = self.machine.confirm_connector_in()
        if not ok:
            raise ProblemError(
                ProblemCode(problem_code or ProblemCode.SAFEHOLD_NOT_HOLDING)
            )
        self._announce(transition)
        self._checkpoint_journal(force=True)
        self._refresh_latest_telemetry()

    def ack_stuck(self) -> None:
        """Acknowledge manual clearance from CONNECTOR_STUCK and enter SAFE_HOLD."""
        ok, transition, problem_code = self.machine.ack_stuck()
        if not ok:
            raise ProblemError(ProblemCode(problem_code or ProblemCode.STUCK_NOT_STUCK))
        self._announce(transition)
        self._checkpoint_journal(force=True)
        self._refresh_latest_telemetry()

    def inject_fault(
        self, fault: str, *, duration_s: float | None = None
    ) -> SimFaultSpec:
        """Inject a simulated SIL fault (forbidden when hardware adapters run)."""
        if self._data_origin != "simulated":
            raise ProblemError(ProblemCode.FAULT_REAL_ADAPTER)
        try:
            spec = self.faults.inject(fault, duration_s=duration_s)
        except (KeyError, ValueError) as exc:
            raise ProblemError(ProblemCode.BAD_PARAMS, {"fault": fault}) from exc
        self._refresh_latest_telemetry()
        return spec

    def clear_fault(self, fault: str = "*") -> bool:
        """Clear one or all simulated SIL faults."""
        if self._data_origin != "simulated":
            raise ProblemError(ProblemCode.FAULT_REAL_ADAPTER)
        try:
            cleared = self.faults.clear(fault)
        except KeyError as exc:
            raise ProblemError(ProblemCode.BAD_PARAMS, {"fault": fault}) from exc
        self._refresh_latest_telemetry()
        return cleared

    def failing_health_checks(self) -> list[HealthCheck]:
        """Health checks failing now, in a fixed order (REQ-GW-023)."""
        last_tick_s = self._last_tick_s
        passed = {
            HealthCheck.SUPERVISION_LOOP: last_tick_s is not None
            and time.monotonic() - last_tick_s <= TICK_MAX_AGE_S,
            HealthCheck.ARM_PORT: self.supervisor.arm_data_fault() is None,
            HealthCheck.KINEMATICS: self._kinematics_loaded,
        }
        return [check for check, ok in passed.items() if not ok]

    def _tick(self) -> None:
        self.faults.prune()
        self._announce(self.supervisor.tick(self._checklist_evidence))
        self._last_tick_s = time.monotonic()
        self._checkpoint_journal()

    def _checkpoint_journal(self, *, force: bool = False) -> None:
        if self._journal is None:
            return
        try:
            self._journal.maybe_write(
                phase=self.machine.phase.value,
                connector_in_inlet=self.machine.connector_in_inlet,
                force=force,
            )
        except OSError as exc:
            logger.warning("Power-loss journal write failed: %s", exc)

    def _refresh_latest_telemetry(self) -> None:
        if self._latest_transition is None:
            return
        self.latest_telemetry = build_snapshot(
            self.machine,
            self._latest_transition,
            data_origin=self._data_origin,
            fault_manager=self.faults,
            build_version=self._build_version,
            build_commit=self._build_commit,
        )

    def _publish_telemetry(self) -> None:
        self._refresh_latest_telemetry()
        assert self.latest_telemetry is not None, "BOOT ends before telemetry"
        self.events.publish_telemetry(self.latest_telemetry.model_dump(mode="json"))

    def _announce(self, transition: Transition | None) -> None:
        if transition is not None:
            self._latest_transition = transition
            self.events.publish_phase(transition)


def _start_loop(
    name: str, period_s: float, step: Callable[[], None]
) -> asyncio.Task[None]:
    loop = asyncio.create_task(_run_on_deadlines(name, period_s, step), name=name)
    loop.add_done_callback(_report_loop_end)
    return loop


async def _run_on_deadlines(
    name: str, period_s: float, step: Callable[[], None]
) -> None:
    """Run `step` on absolute deadlines; a late run is skipped, never run late."""
    deadline_s = time.monotonic()
    while True:
        deadline_s += period_s
        late_s = time.monotonic() - deadline_s
        if late_s > 0:
            if late_s > LATE_WARNING_PERIODS * period_s:
                logger.warning("%s %.0f ms late", name, late_s * 1000)
            deadline_s += (late_s // period_s + 1) * period_s
        await asyncio.sleep(deadline_s - time.monotonic())
        step()


def _report_loop_end(loop: asyncio.Task[None]) -> None:
    if not loop.cancelled() and (error := loop.exception()) is not None:
        logger.error("%s stopped", loop.get_name(), exc_info=error)
