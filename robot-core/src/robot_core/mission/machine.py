"""Mission state machine: phases, reason codes and the single transition gate."""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from robot_core.recording.journal import BootTrace


class Phase(StrEnum):
    """Phases of the mission state machine, named as in contracts/asyncapi.yaml."""

    BOOT = "BOOT"
    S0_IDLE = "S0_IDLE"
    S1_VEHICLE_APPROACHING = "S1_VEHICLE_APPROACHING"
    S2_VEHICLE_SETTLING = "S2_VEHICLE_SETTLING"
    DRIVER_EGRESS = "DRIVER_EGRESS"
    BAY_CLEAR = "BAY_CLEAR"
    S3_IDENTIFYING = "S3_IDENTIFYING"
    S4_SESSION_AUTHORIZING = "S4_SESSION_AUTHORIZING"
    S5_LID_REQUEST = "S5_LID_REQUEST"
    S6_PRECHECK = "S6_PRECHECK"
    S7_ARM_TRANSIT = "S7_ARM_TRANSIT"
    S8_PORT_SEARCH = "S8_PORT_SEARCH"
    S9_PORT_REFINE = "S9_PORT_REFINE"
    S10_ALIGN = "S10_ALIGN"
    S11_INSERT = "S11_INSERT"
    S12_SEAT_VERIFY = "S12_SEAT_VERIFY"
    S13_LOCK = "S13_LOCK"
    S14_HANDSHAKE = "S14_HANDSHAKE"
    S15_CHARGING = "S15_CHARGING"
    S16_STOPPING = "S16_STOPPING"
    S17_UNLOCK_WAIT = "S17_UNLOCK_WAIT"
    S18_EXTRACT = "S18_EXTRACT"
    S19_RETRACT_STOW = "S19_RETRACT_STOW"
    S20_POST_CHARGE = "S20_POST_CHARGE"
    S21_VEHICLE_DEPARTING = "S21_VEHICLE_DEPARTING"
    SAFE_HOLD = "SAFE_HOLD"
    RETRY_SEARCH = "RETRY_SEARCH"
    RETRY_INSERT = "RETRY_INSERT"
    ABORT_UNPLUG = "ABORT_UNPLUG"
    ABORT_RETRACT = "ABORT_RETRACT"
    CONNECTOR_STUCK = "CONNECTOR_STUCK"
    SAFE_STOP = "SAFE_STOP"
    HUMAN_PRESENT_PAUSE = "HUMAN_PRESENT_PAUSE"
    WEATHER_HOLD = "WEATHER_HOLD"
    CALIBRATION_BLOCKED = "CALIBRATION_BLOCKED"
    MAINTENANCE = "MAINTENANCE"
    SESSION_FAILED = "SESSION_FAILED"


class Reason(StrEnum):
    """Stable reason codes carried by transitions (REQ-MIS-003)."""

    BOOT_READY = "fsm.boot.ready"
    IDLE_AFTER_SAFE_HOLD = "fsm.idle.after_safe_hold"
    SAFE_HOLD_ARM_DATA = "fsm.safe_hold.arm_data"
    SAFE_HOLD_RAIL_DATA = "fsm.safe_hold.rail_data"
    SAFE_HOLD_IO_DATA = "fsm.safe_hold.io_data"
    SAFE_HOLD_FORCE_DATA = "fsm.safe_hold.force_data"
    SAFE_HOLD_EXIT_REFUSED = "fsm.safe_hold.exit_refused"
    ESTOP = "fsm.safe_stop.estop"
    STOP_COMMAND = "fsm.safe_stop.stop_command"
    WATCHDOG = "fsm.safe_stop.watchdog"
    HUMAN_PRESENT_PAUSE = "fsm.human_present_pause"
    WEATHER_HOLD = "fsm.weather_hold"
    CALIBRATION_BLOCKED = "fsm.calibration_blocked"
    S5_NO_AUTH_BACKEND = "fsm.s5.no_auth_backend"
    RETRY_SEARCH_NOT_SEEN = "fsm.retry_search.not_seen"
    RETRY_SEARCH_UQ_FAIL = "fsm.retry_search.uq_fail"
    RETRY_SEARCH_ALIGN_FAIL = "fsm.retry_search.align_fail"
    RETRY_INSERT_SEAT_TIMEOUT = "fsm.retry_insert.seat_timeout"
    RETRY_INSERT_FORCE_OVER = "fsm.retry_insert.force_over"
    S16_INLET_OVERTEMP = "fsm.s16.inlet_overtemp"
    S16_SESSION_OVERTIME = "fsm.s16.session_overtime"
    ABORT_UNPLUG_CONNECTOR_IN_INLET = "fsm.abort_unplug.connector_still_in_inlet"
    ABORT_RETRACT_BODY_CONTACT = "fsm.abort_retract.body_contact"
    ABORT_RETRACT_SEARCH_EXHAUSTED = "fsm.abort_retract.search_exhausted"
    ABORT_RETRACT_VEHICLE_MOVED = "fsm.abort_retract.vehicle_moved"
    CONNECTOR_STUCK_BODY_CONTACT = "fsm.connector_stuck.body_contact"
    CONNECTOR_STUCK_IK_DIVERGED = "fsm.connector_stuck.ik_diverged"
    CONNECTOR_STUCK_INSERT_FORCE_3X = "fsm.connector_stuck.insert_force_3x"
    CONNECTOR_STUCK_LOCK_WONT_CLOSE = "fsm.connector_stuck.lock_wont_close"
    CONNECTOR_STUCK_LOCK_WONT_OPEN = "fsm.connector_stuck.lock_wont_open"
    CONNECTOR_STUCK_AXIAL_FORCE = "fsm.connector_stuck.axial_force"
    CONNECTOR_STUCK_UNPLUG_TIMEOUT = "fsm.connector_stuck.unplug_timeout"
    CONNECTOR_STUCK_RETRACT_TIMEOUT = "fsm.connector_stuck.retract_timeout"
    CONNECTOR_STUCK_HOME_TIMEOUT = "fsm.connector_stuck.home_timeout"
    SESSION_FAILED_OUT_OF_REACH = "fsm.session_failed.out_of_reach"
    SESSION_FAILED_SIDE_MISMATCH = "fsm.session_failed.side_mismatch"
    SESSION_FAILED_AUTH_REJECTED = "fsm.session_failed.auth_rejected"
    SESSION_FAILED_AUTH_TIMEOUT = "fsm.session_failed.auth_timeout"
    SESSION_FAILED_FLAP_STUCK = "fsm.session_failed.flap_stuck"
    SESSION_FAILED_CP_NO_9V = "fsm.session_failed.cp_no_9v"
    SESSION_FAILED_HANDSHAKE_TIMEOUT = "fsm.session_failed.handshake_timeout"
    SESSION_FAILED_CONTACTOR_WELDED = "fsm.session_failed.contactor_welded"
    MAINTENANCE_INLET_TYPE_MISMATCH = "fsm.maintenance.inlet_type_mismatch"
    MAINTENANCE_PRECHECK_MACHINE_FAIL = "fsm.maintenance.precheck_machine_fail"
    MAINTENANCE_TRANSIT_TIMEOUT = "fsm.maintenance.transit_timeout"


class SupervisionLevel(StrEnum):
    """Supervision level matching contracts/asyncapi.yaml."""

    OK = "OK"
    SLOW = "SLOW"
    HOLD = "HOLD"
    STOP = "STOP"
    ESTOP = "ESTOP"


SUPERVISION_SPEED_FACTOR: Mapping[SupervisionLevel, float] = MappingProxyType(
    {
        SupervisionLevel.OK: 1.0,
        SupervisionLevel.SLOW: 0.3,
        SupervisionLevel.HOLD: 0.0,
        SupervisionLevel.STOP: 0.0,
        SupervisionLevel.ESTOP: 0.0,
    }
)


class ChecklistItem(StrEnum):
    """Checks that must all pass before SAFE_HOLD ends (REQ-MIS-015)."""

    MOTION_PORT = "chk.motion_port"
    KINEMATICS = "chk.kinematics"
    COLLISION = "chk.collision"
    CAMERA = "chk.camera"
    CALIB = "chk.calib"
    ESTOP = "chk.estop"
    SAFETY_LEVEL = "chk.safety_level"


type ParamValue = str | int | float | bool | None
type Params = Mapping[str, ParamValue]

EXPECTED_NEXT: Mapping[Phase, Phase] = MappingProxyType(
    {
        Phase.BOOT: Phase.SAFE_HOLD,
        Phase.SAFE_HOLD: Phase.S0_IDLE,
        Phase.S0_IDLE: Phase.S1_VEHICLE_APPROACHING,
        Phase.S1_VEHICLE_APPROACHING: Phase.S2_VEHICLE_SETTLING,
        Phase.S2_VEHICLE_SETTLING: Phase.DRIVER_EGRESS,
        Phase.DRIVER_EGRESS: Phase.BAY_CLEAR,
        Phase.BAY_CLEAR: Phase.S3_IDENTIFYING,
        Phase.S3_IDENTIFYING: Phase.S4_SESSION_AUTHORIZING,
        Phase.S4_SESSION_AUTHORIZING: Phase.S5_LID_REQUEST,
        Phase.S5_LID_REQUEST: Phase.S6_PRECHECK,
        Phase.S6_PRECHECK: Phase.S7_ARM_TRANSIT,
        Phase.S7_ARM_TRANSIT: Phase.S8_PORT_SEARCH,
        Phase.S8_PORT_SEARCH: Phase.S9_PORT_REFINE,
        Phase.S9_PORT_REFINE: Phase.S10_ALIGN,
        Phase.S10_ALIGN: Phase.S11_INSERT,
        Phase.S11_INSERT: Phase.S12_SEAT_VERIFY,
        Phase.S12_SEAT_VERIFY: Phase.S13_LOCK,
        Phase.S13_LOCK: Phase.S14_HANDSHAKE,
        Phase.S14_HANDSHAKE: Phase.S15_CHARGING,
        Phase.S15_CHARGING: Phase.S16_STOPPING,
        Phase.S16_STOPPING: Phase.S17_UNLOCK_WAIT,
        Phase.S17_UNLOCK_WAIT: Phase.S18_EXTRACT,
        Phase.S18_EXTRACT: Phase.S19_RETRACT_STOW,
        Phase.S19_RETRACT_STOW: Phase.S20_POST_CHARGE,
        Phase.S20_POST_CHARGE: Phase.S21_VEHICLE_DEPARTING,
        Phase.S21_VEHICLE_DEPARTING: Phase.S0_IDLE,
        Phase.RETRY_SEARCH: Phase.S8_PORT_SEARCH,
        Phase.RETRY_INSERT: Phase.S11_INSERT,
        Phase.ABORT_UNPLUG: Phase.ABORT_RETRACT,
        Phase.ABORT_RETRACT: Phase.S19_RETRACT_STOW,
        Phase.WEATHER_HOLD: Phase.S0_IDLE,
        Phase.CALIBRATION_BLOCKED: Phase.S0_IDLE,
    }
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Snapshot:
    """Inputs of one step, read once per supervision tick (REQ-MIS-009).

    Attributes:
        checklist: Result of each check; None, or no entry, means no data.
        arm_stowed: Whether every measured joint is at the stow pose; None when
            not measured.
        arm_data_fault: Port code telling why the arm data cannot be trusted,
            such as `port.stale_data`; None when it can.
    """

    checklist: Mapping[ChecklistItem, bool | None]
    arm_stowed: bool | None
    arm_data_fault: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Transition:
    """One phase change, with the fields of the phaseChanged event (REQ-MIS-002)."""

    previous: Phase
    phase: Phase
    code: Reason
    params: Params
    expected_next: Phase | None


class MissionMachine:
    """Mission state machine; every phase change is recorded in one place.

    Ordinary changes pass through the gate `_enter`; the operator's recovery
    commands leave SAFE_STOP and CONNECTOR_STUCK through `_transition_unrestricted`.
    The machine reads no device and starts no thread: inputs arrive through its
    methods and time comes from the injected monotonic clock (REQ-MIS-006).
    """

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        *,
        boot_trace: BootTrace | None = None,
        require_safe_hold_ack: bool = False,
    ) -> None:
        self._clock = clock
        self._phase = Phase.BOOT
        self._expected_next = EXPECTED_NEXT.get(Phase.BOOT)
        self._entered_at_s = clock()
        self._elapsed_before_pause_s = 0.0
        self._paused_at_s: float | None = None
        self._failing_checks: tuple[ChecklistItem, ...] = tuple(ChecklistItem)
        self._passing_checks: tuple[ChecklistItem, ...] = ()
        self._last_arm_stowed: bool | None = None
        self._held = False
        self._estop_latched = False
        self._hold_reason: str | None = "boot"
        if boot_trace is not None:
            self._connector_in_inlet = boot_trace.connector_in_inlet
            self._connector_reason: str | None = boot_trace.warning_code
            abnormal_boot = boot_trace.reason.is_warning
        else:
            self._connector_in_inlet = False
            self._connector_reason = None
            abnormal_boot = False
        self._require_safe_hold_ack = (
            require_safe_hold_ack or abnormal_boot or self._connector_in_inlet
        )
        self._acknowledged = not self._require_safe_hold_ack

    @property
    def phase(self) -> Phase:
        return self._phase

    @property
    def expected_next(self) -> Phase | None:
        """Phase entered once the current one's waiting condition is met (REQ-MIS-005).

        SAFE_STOP and HUMAN_PRESENT_PAUSE point back to the phase they interrupted.
        None when the catalogue holds no successor for the current phase.
        """
        return self._expected_next

    @property
    def time_in_phase_s(self) -> float:
        """Seconds spent in the current phase on the injected clock, paused while held."""
        if self._paused_at_s is not None:
            return max(
                0.0,
                self._elapsed_before_pause_s + (self._paused_at_s - self._entered_at_s),
            )
        return max(
            0.0,
            self._elapsed_before_pause_s + (self._clock() - self._entered_at_s),
        )

    @property
    def failing_checks(self) -> tuple[ChecklistItem, ...]:
        """Checks that failed the latest SAFE_HOLD evaluation; all until one runs.

        A check passes only on an explicit True: missing or unknown data fails.
        """
        return self._failing_checks

    @property
    def passing_checks(self) -> tuple[ChecklistItem, ...]:
        """Checks that passed the latest SAFE_HOLD evaluation."""
        return self._passing_checks

    @property
    def hold_reason(self) -> str | None:
        """Reason SAFE_HOLD is active (`boot`, `fault`, `stuck_cleared`), or None."""
        return self._hold_reason if self._phase is Phase.SAFE_HOLD else None

    @property
    def acknowledged(self) -> bool:
        """Whether the operator acknowledged SAFE_HOLD clearance."""
        return self._acknowledged

    @property
    def connector_in_inlet(self) -> bool:
        """Flag indicating the connector may still be inside a vehicle inlet."""
        return self._connector_in_inlet

    @property
    def connector_reason(self) -> str | None:
        """Startup `safehold.*` warning code explaining `connector_in_inlet`."""
        return self._connector_reason

    @property
    def safe_hold_cleared(self) -> bool:
        """True when checklist, stow pose, unplug state and ack all allow idle."""
        return (
            not self._failing_checks
            and self._last_arm_stowed is True
            and not self._connector_in_inlet
            and self._acknowledged
        )

    @property
    def is_held(self) -> bool:
        """Whether operator Hold pause is active."""
        return self._held

    @property
    def supervision_level(self) -> SupervisionLevel:
        """Current supervision level derived from estop, stop, hold and phase."""
        if self._estop_latched:
            return SupervisionLevel.ESTOP
        if self._phase in {Phase.SAFE_STOP, Phase.SAFE_HOLD, Phase.CONNECTOR_STUCK}:
            return SupervisionLevel.STOP
        if self._held or self._phase in {Phase.HUMAN_PRESENT_PAUSE, Phase.WEATHER_HOLD}:
            return SupervisionLevel.HOLD
        return SupervisionLevel.OK

    @property
    def speed_factor(self) -> float:
        """Normalized speed scalar in [0, 1] matching `supervision_level`."""
        return SUPERVISION_SPEED_FACTOR[self.supervision_level]

    def set_connector_in_inlet(self, plugged: bool, reason: str | None = None) -> None:
        """Update the persisted connector-in-inlet flag."""
        self._connector_in_inlet = plugged
        self._connector_reason = reason if plugged else None

    def complete_boot(self) -> Transition | None:
        """End BOOT in SAFE_HOLD; no start enters S0_IDLE directly (REQ-MIS-013).

        Returns None when the machine has already left BOOT.
        """
        if self._phase is not Phase.BOOT:
            return None
        self._hold_reason = "boot"
        return self._enter(Phase.SAFE_HOLD, Reason.BOOT_READY)

    def step(self, snapshot: Snapshot) -> Transition | None:
        """Advance the machine on one snapshot.

        Untrusted arm data forces SAFE_HOLD from any phase but SAFE_STOP and
        CONNECTOR_STUCK (REQ-MOT-024). SAFE_HOLD ends in S0_IDLE only on evidence,
        never on elapsed time: every check passes, the arm is measured at its stow
        pose, the connector is not flagged in the inlet and, when required, the
        operator has acknowledged (REQ-MIS-017).
        """
        self._last_arm_stowed = snapshot.arm_stowed
        if self._phase is Phase.SAFE_HOLD:
            self._passing_checks = tuple(
                item for item in ChecklistItem if snapshot.checklist.get(item) is True
            )
            self._failing_checks = tuple(
                item
                for item in ChecklistItem
                if snapshot.checklist.get(item) is not True
            )
        if snapshot.arm_data_fault is not None:
            return self.force_safe_hold(
                Reason.SAFE_HOLD_ARM_DATA, {"cause": snapshot.arm_data_fault}
            )
        if self._phase is Phase.SAFE_HOLD and self.safe_hold_cleared:
            return self._enter(Phase.S0_IDLE, Reason.IDLE_AFTER_SAFE_HOLD)
        return None

    def force_safe_hold(
        self, code: Reason, params: Params | None = None
    ) -> Transition | None:
        """Enter SAFE_HOLD with a `fsm.safe_hold.*` reason, from any active phase.

        Returns None when the machine already holds, or is in SAFE_STOP or
        CONNECTOR_STUCK.
        """
        if self._phase in {Phase.SAFE_HOLD, Phase.SAFE_STOP, Phase.CONNECTOR_STUCK}:
            return None
        self._hold_reason = "fault" if self._phase is not Phase.BOOT else "boot"
        if self._require_safe_hold_ack:
            self._acknowledged = False
        return self._enter(Phase.SAFE_HOLD, code, params)

    def apply_stop_command(self) -> Transition | None:
        """Enter SAFE_STOP on the operator's Stop command, from any phase (REQ-MIS-066).

        Returns None when the machine is already stopped.
        """
        return self._enter(Phase.SAFE_STOP, Reason.STOP_COMMAND)

    def apply_hold_command(self) -> bool:
        """Engage operator Hold pause, freezing active time-in-phase."""
        changed = not self._held
        if changed:
            self._held = True
            if self._paused_at_s is None:
                self._paused_at_s = self._clock()
        return changed

    def apply_resume_command(
        self, *, estop_latched: bool = False
    ) -> tuple[bool, Transition | None, str | None]:
        """Clear operator Hold or leave SAFE_STOP if the hardware latch allows it."""
        if estop_latched or self._estop_latched:
            return (False, None, "cmd.resume.estop_latched")
        if self._held:
            if self._paused_at_s is not None:
                self._elapsed_before_pause_s += max(
                    0.0, self._paused_at_s - self._entered_at_s
                )
                self._paused_at_s = None
                self._entered_at_s = self._clock()
            self._held = False
        if self._phase is Phase.SAFE_STOP:
            target = self._expected_next
            if target is None or target is Phase.BOOT:
                target = Phase.SAFE_HOLD
            reason = (
                Reason.BOOT_READY
                if target is Phase.SAFE_HOLD
                else Reason.IDLE_AFTER_SAFE_HOLD
            )
            transition = self._transition_unrestricted(target, reason)
            return (True, transition, None)
        return (True, None, None)

    def ack_safe_hold(self) -> tuple[bool, Transition | None, str | None]:
        """Accept SAFE_HOLD exit once checklist, stow pose, and unplug checks pass."""
        if self._phase is not Phase.SAFE_HOLD:
            return (False, None, "cmd.safehold.not_holding")
        if (
            self._failing_checks
            or self._last_arm_stowed is not True
            or self._connector_in_inlet
        ):
            return (False, None, "cmd.safehold.blocked")
        self._acknowledged = True
        transition = self._enter(Phase.S0_IDLE, Reason.IDLE_AFTER_SAFE_HOLD)
        return (True, transition, None)

    def confirm_connector_out(self) -> tuple[bool, str | None]:
        """Operator confirms the connector was physically removed from the inlet."""
        if self._phase is not Phase.SAFE_HOLD:
            return (False, "cmd.safehold.not_holding")
        self._connector_in_inlet = False
        self._connector_reason = None
        return (True, None)

    def confirm_connector_in(self) -> tuple[bool, Transition | None, str | None]:
        """Operator confirms connector is still plugged; enter ABORT_UNPLUG."""
        if self._phase is not Phase.SAFE_HOLD:
            return (False, None, "cmd.safehold.not_holding")
        self._connector_in_inlet = True
        transition = self._transition_unrestricted(
            Phase.ABORT_UNPLUG, Reason.ABORT_UNPLUG_CONNECTOR_IN_INLET
        )
        return (True, transition, None)

    def enter_connector_stuck(
        self, code: Reason, params: Params | None = None
    ) -> Transition | None:
        """Enter CONNECTOR_STUCK latch from any phase except SAFE_STOP."""
        return self._enter(Phase.CONNECTOR_STUCK, code, params)

    def ack_stuck(self) -> tuple[bool, Transition | None, str | None]:
        """Acknowledge connector removal/reset in CONNECTOR_STUCK and enter SAFE_HOLD."""
        if self._phase is not Phase.CONNECTOR_STUCK:
            return (False, None, "cmd.stuck.not_stuck")
        self._connector_in_inlet = False
        self._connector_reason = None
        self._hold_reason = "stuck_cleared"
        self._acknowledged = not self._require_safe_hold_ack
        transition = self._transition_unrestricted(Phase.SAFE_HOLD, Reason.BOOT_READY)
        return (True, transition, None)

    def request_abort(
        self,
        code: Reason = Reason.ABORT_RETRACT_BODY_CONTACT,
        params: Params | None = None,
    ) -> Transition | None:
        """Enter ABORT_RETRACT, automatically redirecting through ABORT_UNPLUG if plugged."""
        return self._enter(Phase.ABORT_RETRACT, code, params)

    def _enter(
        self, phase: Phase, code: Reason, params: Params | None = None
    ) -> Transition | None:
        """The gate of every ordinary phase change (REQ-MIS-002).

        Nothing leaves SAFE_STOP, and CONNECTOR_STUCK only for SAFE_STOP, except
        through the operator's recovery commands (REQ-MIS-051, REQ-MIS-059,
        REQ-MIS-070).
        """
        previous = self._phase
        if previous is Phase.SAFE_STOP:
            return None
        if previous is Phase.CONNECTOR_STUCK and phase is not Phase.SAFE_STOP:
            return None
        if phase is Phase.ABORT_RETRACT and self._connector_in_inlet:
            phase = Phase.ABORT_UNPLUG
            code = Reason.ABORT_UNPLUG_CONNECTOR_IN_INLET
        if phase is previous:
            return None
        return self._commit_transition(phase, code, params)

    def _transition_unrestricted(
        self, phase: Phase, code: Reason, params: Params | None = None
    ) -> Transition | None:
        """Internal transition helper used by explicit operator recovery commands."""
        if phase is self._phase:
            return None
        if phase is Phase.ABORT_RETRACT and self._connector_in_inlet:
            phase = Phase.ABORT_UNPLUG
            code = Reason.ABORT_UNPLUG_CONNECTOR_IN_INLET
        return self._commit_transition(phase, code, params)

    def _commit_transition(
        self, phase: Phase, code: Reason, params: Params | None = None
    ) -> Transition:
        previous = self._phase
        expected_next = (
            previous
            if phase in {Phase.SAFE_STOP, Phase.HUMAN_PRESENT_PAUSE}
            else EXPECTED_NEXT.get(phase)
        )
        transition = Transition(
            previous=previous,
            phase=phase,
            code=code,
            params=MappingProxyType(dict(params or {})),
            expected_next=expected_next,
        )
        self._phase = phase
        self._expected_next = expected_next
        self._entered_at_s = self._clock()
        self._elapsed_before_pause_s = 0.0
        self._paused_at_s = self._clock() if self._held else None
        if phase is Phase.SAFE_HOLD:
            self._passing_checks = ()
            self._failing_checks = tuple(ChecklistItem)
        elif phase in {
            Phase.S11_INSERT,
            Phase.S12_SEAT_VERIFY,
            Phase.S13_LOCK,
            Phase.S14_HANDSHAKE,
            Phase.S15_CHARGING,
            Phase.S16_STOPPING,
            Phase.S17_UNLOCK_WAIT,
            Phase.S18_EXTRACT,
            Phase.ABORT_UNPLUG,
        }:
            self._connector_in_inlet = True
        elif phase in {
            Phase.S0_IDLE,
            Phase.S19_RETRACT_STOW,
            Phase.S20_POST_CHARGE,
            Phase.ABORT_RETRACT,
        }:
            self._connector_in_inlet = False
            self._connector_reason = None
        return transition
