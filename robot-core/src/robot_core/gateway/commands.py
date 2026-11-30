"""Commands over REST; each one's lifecycle goes out on the push channel."""

import logging
import uuid
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from robot_core.gateway.events import CommandState
from robot_core.gateway.problems import ProblemCode, ProblemError, problem_responses
from robot_core.gateway.runtime import CoreRuntime
from robot_core.gateway.sessions import SessionStore
from robot_core.mission.machine import Phase

logger = logging.getLogger(__name__)

# Result codes belong to the command's requirements, not to the error catalogue.
STOP = "stop"
STOP_ENGAGED = "cmd.stop.engaged"


class CommandResult(BaseModel):
    """Result of a command the core carried out (REQ-GW-013)."""

    command_id: str = Field(
        description="Tags the command's lifecycle messages on /api/ws (REQ-GW-007)."
    )
    command: str
    code: str
    params: dict[str, Any]
    phase: Phase = Field(description="Mission phase once the command was handled.")


class InjectFaultRequest(BaseModel):
    """Parameters for injecting a simulated fault (`F01`-`F13`)."""

    fault: str = Field(min_length=1, description="Fault ID F01..F13 or canonical name.")
    duration_s: float | None = Field(
        default=None,
        gt=0.0,
        allow_inf_nan=False,
        description="Fault TTL in seconds on the monotonic clock.",
    )


class ClearFaultRequest(BaseModel):
    """Parameters for clearing one or all simulated faults."""

    fault: str = Field(
        default="*",
        min_length=1,
        description="Fault ID F01..F13, canonical name, or '*' for all.",
    )


def _execute_command(
    runtime: CoreRuntime,
    command: str,
    action: Callable[[], tuple[str, dict[str, Any]]],
) -> CommandResult:
    """Publish pending/accepted and completed/rejected around a runtime command."""
    command_id = str(uuid.uuid7())
    events = runtime.events
    events.publish_command(command_id, command, CommandState.PENDING)
    events.publish_command(command_id, command, CommandState.ACCEPTED)
    try:
        result_code, params = action()
    except ProblemError as problem:
        events.publish_command(
            command_id,
            command,
            CommandState.REJECTED,
            code=problem.code,
            params=problem.params,
        )
        raise
    except Exception:
        logger.exception("command %s %s failed", command, command_id)
        events.publish_command(
            command_id, command, CommandState.REJECTED, code=ProblemCode.INTERNAL
        )
        raise ProblemError(ProblemCode.INTERNAL) from None
    events.publish_command(
        command_id, command, CommandState.COMPLETED, code=result_code, params=params
    )
    return CommandResult(
        command_id=command_id,
        command=command,
        code=result_code,
        params=params,
        phase=runtime.machine.phase,
    )


def command_routes(runtime: CoreRuntime, sessions: SessionStore) -> APIRouter:
    router = APIRouter(dependencies=[Depends(sessions)])

    @router.post(
        "/api/commands/stop",
        responses=problem_responses(ProblemCode.AUTH_REQUIRED, ProblemCode.INTERNAL),
    )
    async def stop() -> CommandResult:
        """Stop: the arm stops at once, then the machine enters SAFE_STOP.

        An operational stop through software, not a safety function: the safety
        functions are hardware (ADR 0005, REQ-MIS-066). The resume command leaves
        SAFE_STOP.
        """

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.request_stop()
            return (STOP_ENGAGED, {})

        return _execute_command(runtime, STOP, _action)

    @router.post(
        "/api/commands/hold",
        responses=problem_responses(ProblemCode.AUTH_REQUIRED, ProblemCode.INTERNAL),
    )
    async def hold() -> CommandResult:
        """Hold: stop active arm motion and pause time-in-phase."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.request_hold()
            return ("cmd.hold.engaged", {})

        return _execute_command(runtime, "hold", _action)

    @router.post(
        "/api/commands/resume",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.RESUME_ESTOP_LATCHED,
            ProblemCode.INTERNAL,
        ),
    )
    async def resume() -> CommandResult:
        """Resume: clear Hold or leave SAFE_STOP if the hardware latch allows."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.request_resume()
            return ("cmd.resume.cleared", {})

        return _execute_command(runtime, "resume", _action)

    @router.post(
        "/api/commands/ack_safe_hold",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.SAFEHOLD_NOT_HOLDING,
            ProblemCode.SAFEHOLD_BLOCKED,
            ProblemCode.INTERNAL,
        ),
    )
    async def ack_safe_hold() -> CommandResult:
        """Accept SAFE_HOLD exit once checklist, stow and unplug checks pass."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.ack_safe_hold()
            return ("cmd.safehold.acknowledged", {})

        return _execute_command(runtime, "ack_safe_hold", _action)

    @router.post(
        "/api/commands/connector_confirmed_out",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.SAFEHOLD_NOT_HOLDING,
            ProblemCode.INTERNAL,
        ),
    )
    async def connector_confirmed_out() -> CommandResult:
        """Operator confirms connector is outside any vehicle inlet."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.confirm_connector_out()
            return ("cmd.safehold.connector_out", {})

        return _execute_command(runtime, "connector_confirmed_out", _action)

    @router.post(
        "/api/commands/connector_confirmed_in",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.SAFEHOLD_NOT_HOLDING,
            ProblemCode.INTERNAL,
        ),
    )
    async def connector_confirmed_in() -> CommandResult:
        """Operator confirms connector remains in inlet; triggers ABORT_UNPLUG."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.confirm_connector_in()
            return ("cmd.safehold.connector_in", {})

        return _execute_command(runtime, "connector_confirmed_in", _action)

    @router.post(
        "/api/commands/ack_stuck",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.STUCK_NOT_STUCK,
            ProblemCode.INTERNAL,
        ),
    )
    async def ack_stuck() -> CommandResult:
        """Clear CONNECTOR_STUCK latch after manual connector verification."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.ack_stuck()
            return ("cmd.stuck.acknowledged", {})

        return _execute_command(runtime, "ack_stuck", _action)

    @router.post(
        "/api/commands/inject_fault",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.FAULT_REAL_ADAPTER,
            ProblemCode.BAD_PARAMS,
            ProblemCode.INTERNAL,
        ),
    )
    async def inject_fault(body: InjectFaultRequest) -> CommandResult:
        """Inject a simulated SIL fault (`F01`-`F13`)."""

        def _action() -> tuple[str, dict[str, Any]]:
            spec = runtime.inject_fault(body.fault, duration_s=body.duration_s)
            return ("cmd.fault.injected", {"fault": spec.fault})

        return _execute_command(runtime, "inject_fault", _action)

    @router.post(
        "/api/commands/clear_fault",
        responses=problem_responses(
            ProblemCode.AUTH_REQUIRED,
            ProblemCode.FAULT_REAL_ADAPTER,
            ProblemCode.BAD_PARAMS,
            ProblemCode.INTERNAL,
        ),
    )
    async def clear_fault(body: ClearFaultRequest) -> CommandResult:
        """Clear a simulated fault by ID/name or '*' for all."""

        def _action() -> tuple[str, dict[str, Any]]:
            runtime.clear_fault(body.fault)
            return ("cmd.fault.cleared", {"fault": body.fault})

        return _execute_command(runtime, "clear_fault", _action)

    @router.post("/api/commands/{command}", include_in_schema=False)
    async def unknown_command(command: str) -> None:
        """A command outside the contract (REQ-GW-012)."""
        raise ProblemError(ProblemCode.UNKNOWN_COMMAND, {"command": command})

    return router
