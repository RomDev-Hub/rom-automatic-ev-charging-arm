"""Unit tests for the SIL F01-F13 simulated fault manager."""

import json
from pathlib import Path

import pytest

from robot_core.adapters.sim.faults import SIM_FAULT_CATALOG, SimFaultManager


class FakeClock:
    """Deterministic clock for fault expiry tests."""

    def __init__(self, initial: float = 0.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_catalog_covers_f01_to_f13_and_matches_error_catalogue() -> None:
    """REQ-SIM-016: F01-F13 specs align with contracts/schemas/error-codes.schema.json."""
    schema_path = (
        Path(__file__).resolve().parents[3]
        / "contracts"
        / "schemas"
        / "error-codes.schema.json"
    )
    catalogue = json.loads(schema_path.read_text(encoding="utf-8"))
    schema_codes = {
        entry["const"] for entry in catalogue["$defs"]["sim.fault"]["oneOf"]
    }

    assert [spec.fault for spec in SIM_FAULT_CATALOG] == [
        f"F{idx:02d}" for idx in range(1, 14)
    ]
    assert {spec.code for spec in SIM_FAULT_CATALOG} == schema_codes


def test_inject_expiry_and_clear_on_monotonic_clock() -> None:
    """Injected faults expose remaining_s and disappear when duration elapses."""
    clock = FakeClock(5.0)
    manager = SimFaultManager(clock)

    spec = manager.inject("F13", duration_s=10.0)
    assert spec.name == "CONTACTOR_WELD"
    assert manager.is_active("F13")

    clock.advance(4.0)
    [entry] = manager.active_faults()
    assert entry.fault == "F13"
    assert entry.code == "sim.fault.contactor_weld"
    assert entry.remaining_s == pytest.approx(6.0)

    clock.advance(6.0)
    assert manager.active_faults() == ()
    assert not manager.is_active("F13")

    manager.inject("CAMERA_DROPOUT", duration_s=15.0)
    assert manager.clear("F01") is True
    assert manager.clear("F01") is False


def test_default_duration_is_ten_seconds() -> None:
    """REQ-SIM-016: a fault injected without a duration lasts 10 s."""
    clock = FakeClock(0.0)
    manager = SimFaultManager(clock)
    manager.inject("F13")
    [entry] = manager.active_faults()
    assert entry.remaining_s == pytest.approx(10.0)
    clock.advance(10.0)
    assert manager.active_faults() == ()


def test_invalid_fault_or_duration_raises() -> None:
    """Unknown fault IDs and non-positive or non-finite durations are rejected."""
    manager = SimFaultManager()
    with pytest.raises(KeyError):
        manager.inject("F99")
    for bad in [0.0, -1.0, float("nan"), float("inf")]:
        with pytest.raises(ValueError):
            manager.inject("F01", duration_s=bad)
