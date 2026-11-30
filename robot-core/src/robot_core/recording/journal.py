"""Atomic power-loss journal recording connector-in-inlet state across restarts."""

import json
import logging
import os
import tempfile
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

STATE_DIR_VARIABLE = "EV_ARM_STATE_DIR"
DEFAULT_STATE_DIR = Path("/var/lib/ev-arm/state")
DEFAULT_JOURNAL_NAME = "mission-journal.json"
DEFAULT_THROTTLE_S = 5.0

logger = logging.getLogger(__name__)


class SafeHoldConnectorReason(StrEnum):
    """Startup connector-in-inlet reasons matching contracts/schemas/error-codes.schema.json."""

    NO_TRACE = "safehold.no_trace"
    CLEAN = "safehold.clean"
    CLEAN_BUT_PLUGGED = "safehold.clean_but_plugged"
    CRASH_PLUGGED = "safehold.crash_plugged"
    CRASH_UNPLUGGED = "safehold.crash_unplugged"
    TRACE_CORRUPT = "safehold.trace_corrupt"

    @property
    def is_warning(self) -> bool:
        """True when startup must surface a warning code on telemetry (REQ-MIS-014)."""
        return self not in {
            SafeHoldConnectorReason.NO_TRACE,
            SafeHoldConnectorReason.CLEAN,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class JournalRecord:
    """Single checkpoint persisted on disk to survive sudden power loss."""

    schema_version: int = 1
    phase: str
    connector_in_inlet: bool
    clean_shutdown: bool = False
    session_id: str | None = None
    bay_id: str | None = None
    updated_at_wall_s: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize into a JSON-compatible dictionary."""
        return {
            "schema_version": self.schema_version,
            "phase": self.phase,
            "connector_in_inlet": self.connector_in_inlet,
            "clean_shutdown": self.clean_shutdown,
            "session_id": self.session_id,
            "bay_id": self.bay_id,
            "updated_at_wall_s": self.updated_at_wall_s,
        }

    @classmethod
    def from_dict(cls, payload: object) -> Self:
        """Validate and parse a persisted JSON dictionary."""
        if not isinstance(payload, dict):
            raise TypeError("journal payload is not a JSON object")
        version = payload.get("schema_version")
        phase = payload.get("phase")
        plugged = payload.get("connector_in_inlet")
        clean = payload.get("clean_shutdown")
        session_id = payload.get("session_id")
        bay_id = payload.get("bay_id")
        updated = payload.get("updated_at_wall_s")
        if version != 1:
            raise ValueError(f"unsupported schema_version: {version!r}")
        if not isinstance(phase, str) or not phase:
            raise ValueError("missing or invalid phase")
        if not isinstance(plugged, bool) or not isinstance(clean, bool):
            raise TypeError("invalid boolean flag")
        if session_id is not None and not isinstance(session_id, str):
            raise TypeError("invalid session_id")
        if bay_id is not None and not isinstance(bay_id, str):
            raise TypeError("invalid bay_id")
        if not isinstance(updated, (int, float)) or isinstance(updated, bool):
            raise TypeError("invalid updated_at_wall_s")
        return cls(
            schema_version=1,
            phase=phase,
            connector_in_inlet=plugged,
            clean_shutdown=clean,
            session_id=session_id,
            bay_id=bay_id,
            updated_at_wall_s=float(updated),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class BootTrace:
    """Result of reading the previous run's journal at startup (REQ-MIS-014)."""

    clean_shutdown: bool
    connector_in_inlet: bool
    reason: SafeHoldConnectorReason
    record: JournalRecord | None = None

    @property
    def warning_code(self) -> str | None:
        """Code to emit on SafeHoldBlock.connector_reason, or None when clean."""
        return self.reason.value if self.reason.is_warning else None


def state_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Persistent state directory (`EV_ARM_STATE_DIR` or `/var/lib/ev-arm/state`)."""
    env = os.environ if environ is None else environ
    return Path(env.get(STATE_DIR_VARIABLE) or DEFAULT_STATE_DIR)


class PowerLossJournal:
    """Atomic, throttled JSON checkpoint writer for power-loss recovery.

    No filesystem calls happen in `__init__` so importing or constructing the
    gateway stays free of side effects (`tests/unit/test_import.py`).
    """

    def __init__(
        self,
        path: Path | None = None,
        *,
        min_interval_s: float = DEFAULT_THROTTLE_S,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        self._path = (
            path if path is not None else DEFAULT_STATE_DIR / DEFAULT_JOURNAL_NAME
        )
        self._min_interval_s = max(0.0, min_interval_s)
        self._clock = clock
        self._wall_clock = wall_clock
        self._last_write_s: float | None = None
        self._last_phase: str | None = None
        self._last_plugged: bool | None = None
        self._last_record: JournalRecord | None = None

    @property
    def path(self) -> Path:
        """Path on disk where the journal checkpoint is stored."""
        return self._path

    def read_boot_trace(self) -> BootTrace:
        """Inspect the existing journal file without creating directories."""
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return BootTrace(
                clean_shutdown=True,
                connector_in_inlet=False,
                reason=SafeHoldConnectorReason.NO_TRACE,
                record=None,
            )
        except (OSError, UnicodeDecodeError) as exc:
            # A torn or garbled file is as unknown as an unreadable one (REQ-REC-004).
            logger.warning("Failed reading boot trace %s: %s", self._path, exc)
            return BootTrace(
                clean_shutdown=False,
                connector_in_inlet=True,
                reason=SafeHoldConnectorReason.TRACE_CORRUPT,
                record=None,
            )

        try:
            record = JournalRecord.from_dict(json.loads(raw))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Corrupt boot trace %s: %s", self._path, exc)
            return BootTrace(
                clean_shutdown=False,
                connector_in_inlet=True,
                reason=SafeHoldConnectorReason.TRACE_CORRUPT,
                record=None,
            )

        if record.clean_shutdown:
            reason = (
                SafeHoldConnectorReason.CLEAN_BUT_PLUGGED
                if record.connector_in_inlet
                else SafeHoldConnectorReason.CLEAN
            )
        else:
            reason = (
                SafeHoldConnectorReason.CRASH_PLUGGED
                if record.connector_in_inlet
                else SafeHoldConnectorReason.CRASH_UNPLUGGED
            )
        return BootTrace(
            clean_shutdown=record.clean_shutdown,
            connector_in_inlet=record.connector_in_inlet,
            reason=reason,
            record=record,
        )

    def maybe_write(
        self,
        *,
        phase: str,
        connector_in_inlet: bool,
        session_id: str | None = None,
        bay_id: str | None = None,
        clean_shutdown: bool = False,
        force: bool = False,
    ) -> bool:
        """Write immediately on phase/plugged transition or after throttle interval."""
        now_s = self._clock()
        due = (
            force
            or clean_shutdown
            or self._last_write_s is None
            or phase != self._last_phase
            or connector_in_inlet != self._last_plugged
            or (now_s - self._last_write_s) >= self._min_interval_s
        )
        if not due:
            return False

        record = JournalRecord(
            phase=phase,
            connector_in_inlet=connector_in_inlet,
            clean_shutdown=clean_shutdown,
            session_id=session_id,
            bay_id=bay_id,
            updated_at_wall_s=self._wall_clock(),
        )
        self._atomic_write(record)
        self._last_write_s = now_s
        self._last_phase = phase
        self._last_plugged = connector_in_inlet
        self._last_record = record
        return True

    def write_clean_shutdown(
        self,
        *,
        phase: str | None = None,
        connector_in_inlet: bool | None = None,
        session_id: str | None = None,
        bay_id: str | None = None,
    ) -> None:
        """Mark the current run as cleanly stopped on disk before exit."""
        resolved_phase = phase
        resolved_plugged = connector_in_inlet
        resolved_session = session_id
        resolved_bay = bay_id
        if self._last_record is not None:
            if resolved_phase is None:
                resolved_phase = self._last_record.phase
            if resolved_plugged is None:
                resolved_plugged = self._last_record.connector_in_inlet
            if resolved_session is None:
                resolved_session = self._last_record.session_id
            if resolved_bay is None:
                resolved_bay = self._last_record.bay_id

        self.maybe_write(
            phase=resolved_phase or "SAFE_HOLD",
            connector_in_inlet=bool(resolved_plugged),
            session_id=resolved_session,
            bay_id=resolved_bay,
            clean_shutdown=True,
            force=True,
        )

    def _atomic_write(self, record: JournalRecord) -> None:
        """Write JSON into a temporary file, fsync, and replace target atomically."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._path.parent,
                prefix=f".{self._path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                tmp_path = Path(handle.name)
                json.dump(record.to_dict(), handle, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self._path)
            tmp_path = None
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
