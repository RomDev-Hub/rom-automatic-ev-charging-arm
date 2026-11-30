"""MCAP-independent unit tests for atomic power-loss journal persistence."""

import json

import pytest

from robot_core.recording.journal import (
    DEFAULT_JOURNAL_NAME,
    PowerLossJournal,
    SafeHoldConnectorReason,
)


class FakeClock:
    """Deterministic clock for journal throttling tests."""

    def __init__(self, initial: float = 0.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_missing_journal_reports_no_trace_and_unplugged(tmp_path) -> None:
    """First boot without trace starts clean and assumes connector is out."""
    journal = PowerLossJournal(tmp_path / "missing_state" / DEFAULT_JOURNAL_NAME)
    trace = journal.read_boot_trace()

    assert trace.clean_shutdown is True
    assert trace.connector_in_inlet is False
    assert trace.reason is SafeHoldConnectorReason.NO_TRACE
    assert trace.warning_code is None
    assert not journal.path.parent.exists()


@pytest.mark.parametrize(
    ("clean_shutdown", "plugged", "expected_reason", "expect_warning"),
    [
        (True, False, SafeHoldConnectorReason.CLEAN, False),
        (True, True, SafeHoldConnectorReason.CLEAN_BUT_PLUGGED, True),
        (False, True, SafeHoldConnectorReason.CRASH_PLUGGED, True),
        (False, False, SafeHoldConnectorReason.CRASH_UNPLUGGED, True),
    ],
)
def test_boot_trace_classification(
    tmp_path, clean_shutdown, plugged, expected_reason, expect_warning
) -> None:
    """Previous shutdown cleanliness and plug flag yield exact safehold.* code."""
    clock = FakeClock(100.0)
    path = tmp_path / "state" / DEFAULT_JOURNAL_NAME
    writer = PowerLossJournal(path, clock=clock, wall_clock=lambda: 1700000000.0)
    writer.maybe_write(
        phase="S15_CHARGING" if plugged else "S0_IDLE",
        connector_in_inlet=plugged,
        session_id="sess-1",
        bay_id="B1",
        clean_shutdown=clean_shutdown,
        force=True,
    )

    trace = PowerLossJournal(path).read_boot_trace()
    assert trace.clean_shutdown is clean_shutdown
    assert trace.connector_in_inlet is plugged
    assert trace.reason is expected_reason
    assert (trace.warning_code is not None) is expect_warning
    assert trace.record is not None
    assert trace.record.bay_id == "B1"


def test_corrupt_journal_assumes_connector_in_inlet_failsafe(tmp_path) -> None:
    """Corrupt JSON must fail safely by assuming connector may be plugged."""
    path = tmp_path / DEFAULT_JOURNAL_NAME
    path.write_text("{corrupt-json", encoding="utf-8")

    trace = PowerLossJournal(path).read_boot_trace()
    assert trace.clean_shutdown is False
    assert trace.connector_in_inlet is True
    assert trace.reason is SafeHoldConnectorReason.TRACE_CORRUPT
    assert trace.warning_code == "safehold.trace_corrupt"


def test_non_utf8_journal_is_corrupt_not_a_startup_error(tmp_path) -> None:
    """REQ-REC-004: bytes that are not UTF-8 read as a corrupt trace, not an error."""
    path = tmp_path / DEFAULT_JOURNAL_NAME
    path.write_bytes(b'{"phase": "S15_CHARGING", \xff\xfe}')

    trace = PowerLossJournal(path).read_boot_trace()
    assert trace.connector_in_inlet is True
    assert trace.reason is SafeHoldConnectorReason.TRACE_CORRUPT


def test_throttle_and_immediate_phase_or_plug_transitions(tmp_path) -> None:
    """Journal throttles steady-state ticks (5 s) but writes immediately on transitions."""
    clock = FakeClock(10.0)
    path = tmp_path / DEFAULT_JOURNAL_NAME
    journal = PowerLossJournal(
        path, min_interval_s=5.0, clock=clock, wall_clock=lambda: 1700000000.0
    )

    assert journal.maybe_write(phase="S0_IDLE", connector_in_inlet=False) is True
    clock.advance(2.0)
    assert journal.maybe_write(phase="S0_IDLE", connector_in_inlet=False) is False
    clock.advance(3.0)
    assert journal.maybe_write(phase="S0_IDLE", connector_in_inlet=False) is True
    # Phase change bypasses throttle immediately.
    clock.advance(0.1)
    assert journal.maybe_write(phase="S11_INSERT", connector_in_inlet=True) is True

    journal.write_clean_shutdown()
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["clean_shutdown"] is True
    assert raw["phase"] == "S11_INSERT"
    assert raw["connector_in_inlet"] is True
