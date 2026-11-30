"""Mission state machine through its public methods, on a virtual clock."""

import pytest

from robot_core.mission.machine import (
    ChecklistItem,
    MissionMachine,
    Phase,
    Reason,
    Snapshot,
    Transition,
)

REQUIRED_CHECKS = (
    "chk.motion_port",
    "chk.kinematics",
    "chk.collision",
    "chk.camera",
    "chk.calib",
    "chk.estop",
    "chk.safety_level",
)
ALL_PASS = {ChecklistItem(code): True for code in REQUIRED_CHECKS}


def evidence(checklist=ALL_PASS, *, arm_stowed=True, arm_data_fault=None) -> Snapshot:
    return Snapshot(
        checklist=checklist, arm_stowed=arm_stowed, arm_data_fault=arm_data_fault
    )


def holding(clock) -> MissionMachine:
    machine = MissionMachine(clock)
    machine.complete_boot()
    return machine


def idle(clock) -> MissionMachine:
    machine = holding(clock)
    machine.step(evidence())
    return machine


def test_boot_ends_in_safe_hold_expecting_idle(clock) -> None:
    """REQ-MIS-013, REQ-MIS-005, REQ-MIS-003: BOOT goes to SAFE_HOLD, never idle."""
    machine = MissionMachine(clock)
    assert machine.phase is Phase.BOOT

    transition = machine.complete_boot()

    assert transition == Transition(
        previous=Phase.BOOT,
        phase=Phase.SAFE_HOLD,
        code="fsm.boot.ready",
        params={},
        expected_next=Phase.S0_IDLE,
    )
    assert machine.phase is Phase.SAFE_HOLD
    assert machine.expected_next is Phase.S0_IDLE


def test_time_in_phase_follows_the_injected_clock(clock) -> None:
    """REQ-MIS-006, REQ-MIS-004: time in phase comes from the injected clock."""
    machine = MissionMachine(clock)
    clock.advance(2.5)
    assert machine.time_in_phase_s == 2.5

    machine.complete_boot()
    assert machine.time_in_phase_s == 0.0

    clock.advance(0.25)
    assert machine.time_in_phase_s == 0.25


@pytest.mark.parametrize(
    "checklist",
    [
        {**ALL_PASS, ChecklistItem.CALIB: False},
        {**ALL_PASS, ChecklistItem.CALIB: None},
        {item: True for item in ALL_PASS if item is not ChecklistItem.CALIB},
    ],
    ids=["failing", "unknown", "missing"],
)
def test_safe_hold_waits_while_a_check_fails_or_lacks_data(clock, checklist) -> None:
    """REQ-MIS-015, REQ-MIS-017: a failing, unknown or missing check keeps the hold."""
    machine = holding(clock)

    assert machine.step(evidence(checklist)) is None
    assert machine.phase is Phase.SAFE_HOLD
    assert machine.failing_checks == ("chk.calib",)


def test_safe_hold_never_ends_on_elapsed_time(clock) -> None:
    """REQ-MIS-017: no amount of waiting replaces the evidence."""
    machine = holding(clock)

    for _ in range(1000):
        clock.advance(1.0)
        assert machine.step(evidence({})) is None

    assert machine.phase is Phase.SAFE_HOLD
    assert machine.failing_checks == REQUIRED_CHECKS


def test_safe_hold_ends_in_idle_once_every_check_passes_with_arm_stowed(
    clock,
) -> None:
    """REQ-MIS-017: the full checklist with the arm at its stow pose ends the hold."""
    machine = holding(clock)

    transition = machine.step(evidence())

    assert transition == Transition(
        previous=Phase.SAFE_HOLD,
        phase=Phase.S0_IDLE,
        code="fsm.idle.after_safe_hold",
        params={},
        expected_next=Phase.S1_VEHICLE_APPROACHING,
    )
    assert machine.phase is Phase.S0_IDLE


@pytest.mark.parametrize("arm_stowed", [False, None], ids=["away", "unknown"])
def test_safe_hold_waits_while_the_arm_is_not_known_to_be_stowed(
    clock, arm_stowed
) -> None:
    """REQ-MIS-017: S0_IDLE follows SAFE_HOLD only with the arm at its stow pose."""
    machine = holding(clock)

    assert machine.step(evidence(arm_stowed=arm_stowed)) is None
    assert machine.phase is Phase.SAFE_HOLD
    assert machine.failing_checks == ()


@pytest.mark.parametrize(
    ("start", "previous"),
    [(MissionMachine, Phase.BOOT), (idle, Phase.S0_IDLE)],
    ids=["BOOT", "S0_IDLE"],
)
def test_any_phase_can_be_forced_into_safe_hold(clock, start, previous) -> None:
    """REQ-MIS-003: a forced hold carries its code; every check fails again."""
    machine = start(clock)

    transition = machine.force_safe_hold(
        Reason.SAFE_HOLD_ARM_DATA, {"cause": "port.stale_data"}
    )

    assert transition == Transition(
        previous=previous,
        phase=Phase.SAFE_HOLD,
        code="fsm.safe_hold.arm_data",
        params={"cause": "port.stale_data"},
        expected_next=Phase.S0_IDLE,
    )
    assert machine.failing_checks == REQUIRED_CHECKS


def test_forcing_safe_hold_while_holding_records_no_transition(clock) -> None:
    """REQ-MIS-002: staying in SAFE_HOLD is no phase change."""
    machine = holding(clock)
    clock.advance(5.0)

    transition = machine.force_safe_hold(
        Reason.SAFE_HOLD_ARM_DATA, {"cause": "port.stale_data"}
    )

    assert transition is None
    assert machine.phase is Phase.SAFE_HOLD
    assert machine.time_in_phase_s == 5.0


def test_untrusted_arm_data_forces_safe_hold_with_its_cause(clock) -> None:
    """REQ-MOT-024: untrusted arm data takes S0_IDLE to SAFE_HOLD."""
    machine = idle(clock)

    transition = machine.step(evidence(arm_data_fault="port.disconnected"))

    assert transition == Transition(
        previous=Phase.S0_IDLE,
        phase=Phase.SAFE_HOLD,
        code="fsm.safe_hold.arm_data",
        params={"cause": "port.disconnected"},
        expected_next=Phase.S0_IDLE,
    )


def test_untrusted_arm_data_keeps_safe_hold_despite_full_evidence(clock) -> None:
    """REQ-MOT-024: SAFE_HOLD does not end on arm data that cannot be trusted."""
    machine = holding(clock)

    assert machine.step(evidence(arm_data_fault="port.stale_data")) is None
    assert machine.phase is Phase.SAFE_HOLD


@pytest.mark.parametrize(
    ("start", "previous"),
    [(MissionMachine, Phase.BOOT), (holding, Phase.SAFE_HOLD), (idle, Phase.S0_IDLE)],
    ids=["BOOT", "SAFE_HOLD", "S0_IDLE"],
)
def test_stop_command_enters_safe_stop_from_any_phase(clock, start, previous) -> None:
    """REQ-MIS-066, REQ-MIS-005: SAFE_STOP with its own code, pointing back."""
    machine = start(clock)

    transition = machine.apply_stop_command()

    assert transition == Transition(
        previous=previous,
        phase=Phase.SAFE_STOP,
        code="fsm.safe_stop.stop_command",
        params={},
        expected_next=previous,
    )
    assert machine.phase is Phase.SAFE_STOP
    assert machine.expected_next is previous


def test_untrusted_arm_data_keeps_safe_stop(clock) -> None:
    """REQ-MIS-051: untrusted arm data cannot turn SAFE_STOP into SAFE_HOLD."""
    machine = idle(clock)
    machine.apply_stop_command()

    assert machine.step(evidence(arm_data_fault="port.disconnected")) is None
    assert machine.phase is Phase.SAFE_STOP


def test_thirty_seven_phases_defined() -> None:
    """REQ-MIS-001: MissionMachine defines all 37 contract phases."""
    assert len(Phase) == 37
    assert Phase.CONNECTOR_STUCK == "CONNECTOR_STUCK"
    assert Phase.ABORT_UNPLUG == "ABORT_UNPLUG"


def test_abnormal_boot_trace_requires_confirm_and_ack(clock) -> None:
    """REQ-MIS-014, REQ-MIS-020: crash-while-plugged blocks auto-idle until cleared."""
    from robot_core.recording.journal import BootTrace, SafeHoldConnectorReason

    trace = BootTrace(
        clean_shutdown=False,
        connector_in_inlet=True,
        reason=SafeHoldConnectorReason.CRASH_PLUGGED,
        record=None,
    )
    machine = MissionMachine(clock, boot_trace=trace)
    machine.complete_boot()

    assert machine.step(evidence()) is None
    assert machine.phase is Phase.SAFE_HOLD
    assert machine.connector_in_inlet is True
    assert machine.connector_reason == "safehold.crash_plugged"
    assert machine.acknowledged is False

    ok, transition, code = machine.ack_safe_hold()
    assert not ok
    assert transition is None
    assert code == "cmd.safehold.blocked"

    confirmed, c_code = machine.confirm_connector_out()
    assert confirmed and c_code is None
    ok2, trans2, code2 = machine.ack_safe_hold()
    assert ok2 and code2 is None
    assert trans2 is not None and trans2.phase is Phase.S0_IDLE


def test_abort_retract_redirects_to_abort_unplug_when_plugged(clock) -> None:
    """REQ-MIS-023: ABORT_RETRACT with connector_in_inlet redirects via ABORT_UNPLUG."""
    machine = idle(clock)
    machine.set_connector_in_inlet(True)

    transition = machine.request_abort(Reason.ABORT_RETRACT_BODY_CONTACT)
    assert transition is not None
    assert transition.phase is Phase.ABORT_UNPLUG
    assert transition.code is Reason.ABORT_UNPLUG_CONNECTOR_IN_INLET


def test_hold_pauses_phase_timer_and_resume_unpauses(clock) -> None:
    """REQ-MIS-006: HOLD freezes time_in_phase_s and Resume continues it."""
    from robot_core.mission.machine import SupervisionLevel

    machine = idle(clock)
    clock.advance(1.5)
    assert machine.time_in_phase_s == 1.5

    assert machine.apply_hold_command() is True
    assert machine.supervision_level is SupervisionLevel.HOLD
    assert machine.speed_factor == 0.0
    clock.advance(4.0)
    assert machine.time_in_phase_s == 1.5

    ok, trans, code = machine.apply_resume_command()
    assert ok and trans is None and code is None
    assert machine.supervision_level is SupervisionLevel.OK
    clock.advance(2.0)
    assert machine.time_in_phase_s == 3.5


def test_connector_stuck_latches_and_clears_via_ack_stuck(clock) -> None:
    """CONNECTOR_STUCK refuses step/safe_hold until operator calls ack_stuck."""
    machine = idle(clock)
    trans = machine.enter_connector_stuck(Reason.CONNECTOR_STUCK_AXIAL_FORCE)
    assert trans is not None and trans.phase is Phase.CONNECTOR_STUCK

    assert machine.force_safe_hold(Reason.SAFE_HOLD_ARM_DATA) is None
    assert machine.phase is Phase.CONNECTOR_STUCK

    ok, cleared_trans, code = machine.ack_stuck()
    assert ok and code is None
    assert cleared_trans is not None and cleared_trans.phase is Phase.SAFE_HOLD
