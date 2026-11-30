// Generated from contracts/openapi.json by contract-types.ts; do not edit.
export interface paths {
  "/api/health": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Read Health
     * @description Answer 200 while every health check passes, else 503 naming the failing.
     *
     *     The checks: the supervision loop ticked within the last second, the arm port
     *     is connected with fresh data and no latched fault, and the kinematics library
     *     is loaded. No session is needed and no operating data is returned
     *     (REQ-GW-023).
     */
    get: operations["read_health_api_health_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/session": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Read Session
     * @description The account and roles of the current session.
     */
    get: operations["read_session_api_session_get"];
    put?: never;
    /**
     * Open Session
     * @description Log in, and receive the session cookie.
     *
     *     The cookie is Secure, HttpOnly and SameSite=Strict, with a new identifier
     *     each time (REQ-AUTH-004). Credentials travel in the body, never in the URL
     *     (REQ-AUTH-005).
     */
    post: operations["open_session_api_session_post"];
    /**
     * Close Session
     * @description Log out: the session ends on the server and the cookie is cleared.
     */
    delete: operations["close_session_api_session_delete"];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/stop": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Stop
     * @description Stop: the arm stops at once, then the machine enters SAFE_STOP.
     *
     *     An operational stop through software, not a safety function: the safety
     *     functions are hardware (ADR 0005, REQ-MIS-066). The resume command leaves
     *     SAFE_STOP.
     */
    post: operations["stop_api_commands_stop_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/hold": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Hold
     * @description Hold: stop active arm motion and pause time-in-phase.
     */
    post: operations["hold_api_commands_hold_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/resume": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Resume
     * @description Resume: clear Hold or leave SAFE_STOP if the hardware latch allows.
     */
    post: operations["resume_api_commands_resume_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/ack_safe_hold": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Ack Safe Hold
     * @description Accept SAFE_HOLD exit once checklist, stow and unplug checks pass.
     */
    post: operations["ack_safe_hold_api_commands_ack_safe_hold_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/connector_confirmed_out": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Connector Confirmed Out
     * @description Operator confirms connector is outside any vehicle inlet.
     */
    post: operations["connector_confirmed_out_api_commands_connector_confirmed_out_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/connector_confirmed_in": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Connector Confirmed In
     * @description Operator confirms connector remains in inlet; triggers ABORT_UNPLUG.
     */
    post: operations["connector_confirmed_in_api_commands_connector_confirmed_in_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/ack_stuck": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Ack Stuck
     * @description Clear CONNECTOR_STUCK latch after manual connector verification.
     */
    post: operations["ack_stuck_api_commands_ack_stuck_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/inject_fault": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Inject Fault
     * @description Inject a simulated SIL fault (`F01`-`F13`).
     */
    post: operations["inject_fault_api_commands_inject_fault_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/commands/clear_fault": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Clear Fault
     * @description Clear a simulated fault by ID/name or '*' for all.
     */
    post: operations["clear_fault_api_commands_clear_fault_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/telemetry": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Read Telemetry
     * @description The latest telemetry snapshot, as pushed on /api/ws (REQ-GW-019).
     */
    get: operations["read_telemetry_api_telemetry_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
}
export type webhooks = Record<string, never>;
export interface components {
  schemas: {
    /**
     * BlockUnavailable
     * @description A block that could not be built (REQ-GW-017).
     */
    BlockUnavailable: {
      /**
       * Unavailable
       * @default true
       * @constant
       */
      unavailable: true;
      /**
       * Code
       * @default err.telemetry.block_unavailable
       */
      code: string;
    };
    /**
     * BuildBlock
     * @description Running software version metadata.
     */
    BuildBlock: {
      /** Version */
      version: string;
      /** Commit */
      commit: string;
    };
    /**
     * ClearFaultRequest
     * @description Parameters for clearing one or all simulated faults.
     */
    ClearFaultRequest: {
      /**
       * Fault
       * @description Fault ID F01..F13, canonical name, or '*' for all.
       * @default *
       */
      fault: string;
    };
    /**
     * CommandResult
     * @description Result of a command the core carried out (REQ-GW-013).
     */
    CommandResult: {
      /**
       * Command Id
       * @description Tags the command's lifecycle messages on /api/ws (REQ-GW-007).
       */
      command_id: string;
      /** Command */
      command: string;
      /** Code */
      code: string;
      /** Params */
      params: {
        [key: string]: unknown;
      };
      /** @description Mission phase once the command was handled. */
      phase: components["schemas"]["Phase"];
    };
    /** Credentials */
    Credentials: {
      /** Username */
      username: string;
      /** Password */
      password: string;
    };
    /**
     * HealthReport
     * @description Every health check passes.
     */
    HealthReport: {
      /**
       * Status
       * @constant
       */
      status: "ok";
    };
    /**
     * InjectFaultRequest
     * @description Parameters for injecting a simulated fault (`F01`-`F13`).
     */
    InjectFaultRequest: {
      /**
       * Fault
       * @description Fault ID F01..F13 or canonical name.
       */
      fault: string;
      /**
       * Duration S
       * @description Fault TTL in seconds on the monotonic clock.
       */
      duration_s?: number | null;
    };
    /**
     * Phase
     * @description Phases of the mission state machine, named as in contracts/asyncapi.yaml.
     * @enum {string}
     */
    Phase:
      | "BOOT"
      | "S0_IDLE"
      | "S1_VEHICLE_APPROACHING"
      | "S2_VEHICLE_SETTLING"
      | "DRIVER_EGRESS"
      | "BAY_CLEAR"
      | "S3_IDENTIFYING"
      | "S4_SESSION_AUTHORIZING"
      | "S5_LID_REQUEST"
      | "S6_PRECHECK"
      | "S7_ARM_TRANSIT"
      | "S8_PORT_SEARCH"
      | "S9_PORT_REFINE"
      | "S10_ALIGN"
      | "S11_INSERT"
      | "S12_SEAT_VERIFY"
      | "S13_LOCK"
      | "S14_HANDSHAKE"
      | "S15_CHARGING"
      | "S16_STOPPING"
      | "S17_UNLOCK_WAIT"
      | "S18_EXTRACT"
      | "S19_RETRACT_STOW"
      | "S20_POST_CHARGE"
      | "S21_VEHICLE_DEPARTING"
      | "SAFE_HOLD"
      | "RETRY_SEARCH"
      | "RETRY_INSERT"
      | "ABORT_UNPLUG"
      | "ABORT_RETRACT"
      | "CONNECTOR_STUCK"
      | "SAFE_STOP"
      | "HUMAN_PRESENT_PAUSE"
      | "WEATHER_HOLD"
      | "CALIBRATION_BLOCKED"
      | "MAINTENANCE"
      | "SESSION_FAILED";
    /**
     * PhaseBlock
     * @description Current phase and the latest phase change (REQ-MIS-004).
     */
    PhaseBlock: {
      phase: components["schemas"]["Phase"];
      previous: components["schemas"]["Phase"];
      expected_next: components["schemas"]["Phase"] | null;
      /**
       * Since S
       * @description Time in the current phase (s), on the monotonic clock.
       */
      since_s: number;
      note: components["schemas"]["PhaseNote"];
    };
    /**
     * PhaseNote
     * @description Reason code and parameters of the latest phase change.
     */
    PhaseNote: {
      /** Code */
      code: string;
      /** Params */
      params: {
        [key: string]: unknown;
      };
    };
    /**
     * Role
     * @description Account roles of docs/requirements/gateway-config-data.md.
     * @enum {string}
     */
    Role: "operator" | "maintainer" | "admin";
    /**
     * SafeHoldBlock
     * @description SAFE_HOLD status and checklist evaluation results (REQ-MIS-016).
     */
    SafeHoldBlock: {
      /** Active */
      active: boolean;
      /** Reason */
      reason?: string | null;
      /** Passed */
      passed: string[];
      /** Failed */
      failed: string[];
      /** Acknowledged */
      acknowledged: boolean;
      /** Connector In Inlet */
      connector_in_inlet: boolean;
      /** Connector Reason */
      connector_reason?: string | null;
    };
    /**
     * SessionInfo
     * @description The account of the session, without any secret (REQ-AUTH-008).
     */
    SessionInfo: {
      /** Username */
      username: string;
      /** Roles */
      roles: components["schemas"]["Role"][];
    };
    /**
     * SimFaultEntry
     * @description One active SIL fault entry (REQ-SIM-016).
     */
    SimFaultEntry: {
      /** Fault */
      fault: string;
      /** Name */
      name: string;
      /** Code */
      code: string;
      /** Remaining S */
      remaining_s: number;
    };
    /**
     * SimFaultsBlock
     * @description Currently active simulated faults; always empty on measured hardware.
     */
    SimFaultsBlock: {
      /** Active */
      active: components["schemas"]["SimFaultEntry"][];
    };
    SupervisionBlock: {
      [key: string]: unknown;
    };
    /**
     * SupervisionLevel
     * @description Supervision level matching contracts/asyncapi.yaml.
     * @enum {string}
     */
    SupervisionLevel: "OK" | "SLOW" | "HOLD" | "STOP" | "ESTOP";
    /**
     * TelemetryData
     * @description One telemetry snapshot (REQ-GW-016), alike on /api/ws and over REST.
     */
    TelemetryData: {
      /**
       * Data Origin
       * @enum {string}
       */
      data_origin: "measured" | "simulated";
      /** Phase */
      phase:
        | components["schemas"]["PhaseBlock"]
        | components["schemas"]["BlockUnavailable"];
      /** Safe Hold */
      safe_hold:
        | components["schemas"]["SafeHoldBlock"]
        | components["schemas"]["BlockUnavailable"];
      /** Supervision */
      supervision:
        | components["schemas"]["SupervisionBlock"]
        | components["schemas"]["BlockUnavailable"];
      session: components["schemas"]["BlockUnavailable"];
      lot: components["schemas"]["BlockUnavailable"];
      motion: components["schemas"]["BlockUnavailable"];
      devices: components["schemas"]["BlockUnavailable"];
      perception: components["schemas"]["BlockUnavailable"];
      /** Sim Faults */
      sim_faults:
        | components["schemas"]["SimFaultsBlock"]
        | components["schemas"]["BlockUnavailable"];
      health: components["schemas"]["BlockUnavailable"];
      /** Build */
      build:
        | components["schemas"]["BuildBlock"]
        | components["schemas"]["BlockUnavailable"];
    };
    /**
     * ProblemCode
     * @description Catalogue codes the gateway answers with.
     * @enum {string}
     */
    ProblemCode:
      | "err.auth.required"
      | "err.auth.invalid_credentials"
      | "err.not_found"
      | "err.internal"
      | "err.not_ready"
      | "cmd.bad_params"
      | "cmd.unknown"
      | "cmd.resume.estop_latched"
      | "cmd.safehold.not_holding"
      | "cmd.safehold.blocked"
      | "cmd.stuck.not_stuck"
      | "cmd.fault.real_adapter"
      | "cmd.calib.degenerate_geometry"
      | "gate.hold_active";
    /**
     * Problem
     * @description Problem details (RFC 9457) with the catalogue code and its parameters.
     */
    Problem: {
      /** Type */
      type: string;
      /** Status */
      status: number;
      /** Title */
      title: string;
      code: components["schemas"]["ProblemCode"];
      /** Params */
      params: {
        [key: string]: unknown;
      };
    };
  };
  responses: never;
  parameters: never;
  requestBodies: never;
  headers: never;
  pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
  read_health_api_health_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HealthReport"];
        };
      };
      /** @description `err.not_ready`: System not ready */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  read_session_api_session_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["SessionInfo"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  open_session_api_session_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["Credentials"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["SessionInfo"];
        };
      };
      /** @description `err.auth.invalid_credentials`: Incorrect username or password */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.bad_params`: Command parameters missing, mistyped or out of range */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  close_session_api_session_delete: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  stop_api_commands_stop_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  hold_api_commands_hold_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  resume_api_commands_resume_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.resume.estop_latched`: Hardware emergency stop latch not reset */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  ack_safe_hold_api_commands_ack_safe_hold_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.safehold.not_holding`: The machine is not in SAFE_HOLD; `cmd.safehold.blocked`: The SAFE_HOLD checklist has not passed */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  connector_confirmed_out_api_commands_connector_confirmed_out_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.safehold.not_holding`: The machine is not in SAFE_HOLD */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  connector_confirmed_in_api_commands_connector_confirmed_in_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.safehold.not_holding`: The machine is not in SAFE_HOLD */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  ack_stuck_api_commands_ack_stuck_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.stuck.not_stuck`: The machine is not in CONNECTOR_STUCK */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  inject_fault_api_commands_inject_fault_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["InjectFaultRequest"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.fault.real_adapter`: Simulated faults cannot be injected or cleared while a real adapter runs */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.bad_params`: Command parameters missing, mistyped or out of range */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  clear_fault_api_commands_clear_fault_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["ClearFaultRequest"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CommandResult"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.fault.real_adapter`: Simulated faults cannot be injected or cleared while a real adapter runs */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `cmd.bad_params`: Command parameters missing, mistyped or out of range */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.internal`: Internal system error */
      500: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
  read_telemetry_api_telemetry_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["TelemetryData"];
        };
      };
      /** @description `err.auth.required`: Not signed in or the session has expired */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
      /** @description `err.not_ready`: System not ready */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["Problem"];
        };
      };
    };
  };
}
