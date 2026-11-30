"""Simulated fault catalog (F01-F13) and TTL manager for SIL verification."""

import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

DEFAULT_FAULT_DURATION_S = 10.0  # REQ-SIM-016


@dataclass(frozen=True, slots=True, kw_only=True)
class SimFaultSpec:
    """Definition of one injectable SIL fault matching error-codes.schema.json."""

    fault: str
    name: str
    code: str


SIM_FAULT_CATALOG: tuple[SimFaultSpec, ...] = (
    SimFaultSpec(fault="F01", name="CAMERA_DROPOUT", code="sim.fault.camera_dropout"),
    SimFaultSpec(fault="F02", name="SUN_GLARE", code="sim.fault.sun_glare"),
    SimFaultSpec(fault="F03", name="LENS_BLUR", code="sim.fault.lens_blur"),
    SimFaultSpec(fault="F04", name="CALIB_DRIFT", code="sim.fault.calib_drift"),
    SimFaultSpec(fault="F05", name="PORT_VIBRATION", code="sim.fault.port_vibration"),
    SimFaultSpec(fault="F06", name="FLAP_STUCK", code="sim.fault.flap_stuck"),
    SimFaultSpec(fault="F07", name="FORCE_OVERLOAD", code="sim.fault.force_overload"),
    SimFaultSpec(fault="F08", name="CP_WIRE_FAULT", code="sim.fault.cp_wire_fault"),
    SimFaultSpec(fault="F09", name="LOCK_PIN_JAM", code="sim.fault.lock_pin_jam"),
    SimFaultSpec(fault="F10", name="UNLOCK_JAM", code="sim.fault.unlock_jam"),
    SimFaultSpec(fault="F11", name="INLET_OVERHEAT", code="sim.fault.inlet_overheat"),
    SimFaultSpec(fault="F12", name="HUMAN_INTRUSION", code="sim.fault.human_intrusion"),
    SimFaultSpec(fault="F13", name="CONTACTOR_WELD", code="sim.fault.contactor_weld"),
)

_BY_ID: Mapping[str, SimFaultSpec] = MappingProxyType(
    {spec.fault: spec for spec in SIM_FAULT_CATALOG}
)
_BY_NAME: Mapping[str, SimFaultSpec] = MappingProxyType(
    {spec.name: spec for spec in SIM_FAULT_CATALOG}
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ActiveSimFault:
    """Active fault entry shaped for `SimFaultsBlock` in contracts/asyncapi.yaml."""

    fault: str
    name: str
    code: str
    remaining_s: float


class SimFaultManager:
    """In-memory SIL fault injector driven by the mission clock (REQ-SIM-016)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._expires_at_s: dict[str, float] = {}

    @staticmethod
    def resolve(fault: str) -> SimFaultSpec:
        """Look up a fault by ID (`F01`-`F13`) or canonical name."""
        normalized = fault.strip().upper()
        spec = _BY_ID.get(normalized) or _BY_NAME.get(normalized)
        if spec is None:
            raise KeyError(fault)
        return spec

    def inject(self, fault: str, *, duration_s: float | None = None) -> SimFaultSpec:
        """Activate `fault` for `duration_s` seconds (default 10 s)."""
        spec = self.resolve(fault)
        ttl_s = DEFAULT_FAULT_DURATION_S if duration_s is None else float(duration_s)
        if not math.isfinite(ttl_s) or ttl_s <= 0.0:
            raise ValueError("duration_s must be finite and positive")
        self.prune()
        self._expires_at_s[spec.fault] = self._clock() + ttl_s
        return spec

    def clear(self, fault: str) -> bool:
        """Clear a single fault ID/name, or all faults when passed `*` / `ALL`."""
        self.prune()
        token = fault.strip().upper()
        if token in {"*", "ALL"}:
            had_any = bool(self._expires_at_s)
            self._expires_at_s.clear()
            return had_any
        spec = self.resolve(token)
        return self._expires_at_s.pop(spec.fault, None) is not None

    def clear_all(self) -> None:
        """Remove every active simulated fault."""
        self._expires_at_s.clear()

    def prune(self) -> list[str]:
        """Expire faults whose monotonic deadline has passed."""
        now_s = self._clock()
        expired = [
            fault_id
            for fault_id, deadline_s in self._expires_at_s.items()
            if now_s >= deadline_s
        ]
        for fault_id in expired:
            del self._expires_at_s[fault_id]
        return sorted(expired)

    def active_faults(self) -> tuple[ActiveSimFault, ...]:
        """Currently active faults sorted by fault ID with remaining duration >= 0."""
        now_s = self._clock()
        self.prune()
        entries: list[ActiveSimFault] = []
        for fault_id in sorted(self._expires_at_s):
            spec = _BY_ID[fault_id]
            remaining = max(0.0, self._expires_at_s[fault_id] - now_s)
            entries.append(
                ActiveSimFault(
                    fault=spec.fault,
                    name=spec.name,
                    code=spec.code,
                    remaining_s=round(remaining, 3),
                )
            )
        return tuple(entries)

    def is_active(self, fault: str) -> bool:
        """Whether the given fault ID or name is active now."""
        spec = self.resolve(fault)
        self.prune()
        return spec.fault in self._expires_at_s
