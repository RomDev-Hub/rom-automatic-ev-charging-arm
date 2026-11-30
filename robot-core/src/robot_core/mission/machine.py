"""Mission state machine: phases, reason codes and the single transition gate."""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType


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
    """Mission state machine; every phase change passes through one gate.

    The machine reads no device and starts no thread: inputs arrive through its
    methods and time comes from the injected monotonic clock (REQ-MIS-006).
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._phase = Phase.BOOT
        self._expected_next = EXPECTED_NEXT.get(Phase.BOOT)
        self._entered_at_s = clock()
        self._failing_checks: tuple[ChecklistItem, ...] = tuple(ChecklistItem)

    @property
    def phase(self) -> Phase:
        return self._phase

    @property
    def expected_next(self) -> Phase | None:
        """Phase entered once the current one's waiting condition is met (REQ-MIS-005).

        SAFE_STOP points back to the phase it stopped. None when the catalogue holds
        no successor for the current phase.
        """
        return self._expected_next

    @property
    def time_in_phase_s(self) -> float:
        """Seconds spent in the current phase, on the injected clock."""
        return self._clock() - self._entered_at_s

    @property
    def failing_checks(self) -> tuple[ChecklistItem, ...]:
        """Checks that failed the latest SAFE_HOLD evaluation; all until one runs.

        A check passes only on an explicit True: missing or unknown data fails.
        """
        return self._failing_checks

    def complete_boot(self) -> Transition | None:
        """End BOOT in SAFE_HOLD; no start enters S0_IDLE directly (REQ-MIS-013).

        Returns None when the machine has already left BOOT.
        """
        if self._phase is not Phase.BOOT:
            return None
        return self._enter(Phase.SAFE_HOLD, Reason.BOOT_READY)

    def step(self, snapshot: Snapshot) -> Transition | None:
        """Advance the machine on one snapshot.

        Untrusted arm data forces SAFE_HOLD from any phase but SAFE_STOP
        (REQ-MOT-024). SAFE_HOLD ends in S0_IDLE only on evidence, never on elapsed
        time: every check passes and the arm is measured at its stow pose
        (REQ-MIS-017).
        """
        if self._phase is Phase.SAFE_HOLD:
            self._failing_checks = tuple(
                item
                for item in ChecklistItem
                if snapshot.checklist.get(item) is not True
            )
        if snapshot.arm_data_fault is not None:
            return self.force_safe_hold(
                Reason.SAFE_HOLD_ARM_DATA, {"cause": snapshot.arm_data_fault}
            )
        if (
            self._phase is Phase.SAFE_HOLD
            and not self._failing_checks
            and snapshot.arm_stowed is True
        ):
            return self._enter(Phase.S0_IDLE, Reason.IDLE_AFTER_SAFE_HOLD)
        return None

    def force_safe_hold(
        self, code: Reason, params: Params | None = None
    ) -> Transition | None:
        """Enter SAFE_HOLD with a `fsm.safe_hold.*` reason, from any phase.

        Returns None when the machine already holds, or is in SAFE_STOP.
        """
        return self._enter(Phase.SAFE_HOLD, code, params)

    def apply_stop_command(self) -> Transition | None:
        """Enter SAFE_STOP on the operator's Stop command, from any phase (REQ-MIS-066).

        Returns None when the machine is already stopped.
        """
        return self._enter(Phase.SAFE_STOP, Reason.STOP_COMMAND)

    def _enter(
        self, phase: Phase, code: Reason, params: Params | None = None
    ) -> Transition | None:
        """The single gate of every phase change (REQ-MIS-002).

        Nothing leaves SAFE_STOP but a restart until the resume command exists
        (REQ-MIS-051, REQ-MIS-070).
        """
        previous = self._phase
        if phase is previous or previous is Phase.SAFE_STOP:
            return None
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
        if phase is Phase.SAFE_HOLD:
            self._failing_checks = tuple(ChecklistItem)
        return transition
