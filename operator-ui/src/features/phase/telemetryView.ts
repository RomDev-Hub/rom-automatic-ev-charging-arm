import type { components } from "../../shared/contracts/asyncapi";
import { isRecord } from "../../shared/isRecord";
import type { Unchecked } from "../push/pushChannel";

type Schemas = components["schemas"];
export type SupervisionLevel = Schemas["SupervisionLevel"];

export interface SafeHoldView {
  active: boolean;
  reason: string | null;
  passed: readonly string[];
  failed: readonly string[];
  acknowledged: boolean;
  connectorInInlet: boolean;
  connectorReason: string | null;
}

export interface SupervisionView {
  level: SupervisionLevel;
  speedFactor: number | null;
  code: string | null;
  personClearanceM: number | null;
  bodyClearanceM: number | null;
}

export interface SimFaultItemView {
  fault: string;
  name: string;
  code: string;
  remainingS: number;
}

export interface BuildView {
  version: string;
  commit: string;
}

export interface TelemetryView {
  dataOrigin: "measured" | "simulated" | null;
  safeHold: SafeHoldView | null;
  supervision: SupervisionView | null;
  simFaults: readonly SimFaultItemView[] | null;
  build: BuildView | null;
}

export const EMPTY_TELEMETRY: TelemetryView = {
  dataOrigin: null,
  safeHold: null,
  supervision: null,
  simFaults: null,
  build: null,
};

const SUPERVISION_LEVELS = new Set<SupervisionLevel>([
  "OK",
  "SLOW",
  "HOLD",
  "STOP",
  "ESTOP",
]);

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function asStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === "string");
}

function parseSafeHold(raw: unknown): SafeHoldView | null {
  if (!isRecord(raw) || raw.unavailable === true) return null;
  if (
    typeof raw.active !== "boolean" ||
    typeof raw.acknowledged !== "boolean" ||
    typeof raw.connector_in_inlet !== "boolean"
  ) {
    return null;
  }
  return {
    active: raw.active,
    reason: typeof raw.reason === "string" ? raw.reason : null,
    passed: asStringArray(raw.passed),
    failed: asStringArray(raw.failed),
    acknowledged: raw.acknowledged,
    connectorInInlet: raw.connector_in_inlet,
    connectorReason:
      typeof raw.connector_reason === "string" ? raw.connector_reason : null,
  };
}

function parseSupervision(raw: unknown): SupervisionView | null {
  if (!isRecord(raw) || raw.unavailable === true) return null;
  if (
    typeof raw.level !== "string" ||
    !SUPERVISION_LEVELS.has(raw.level as SupervisionLevel)
  ) {
    return null;
  }
  return {
    level: raw.level as SupervisionLevel,
    speedFactor: isFiniteNumber(raw.speed_factor) ? raw.speed_factor : null,
    code: typeof raw.code === "string" ? raw.code : null,
    personClearanceM: isFiniteNumber(raw.person_clearance_m)
      ? raw.person_clearance_m
      : null,
    bodyClearanceM: isFiniteNumber(raw.body_clearance_m)
      ? raw.body_clearance_m
      : null,
  };
}

function parseSimFaults(raw: unknown): readonly SimFaultItemView[] | null {
  if (!isRecord(raw) || raw.unavailable === true) return null;
  if (!Array.isArray(raw.active)) return null;
  const entries: SimFaultItemView[] = [];
  for (const item of raw.active) {
    if (!isRecord(item)) continue;
    if (
      typeof item.fault === "string" &&
      typeof item.name === "string" &&
      typeof item.code === "string" &&
      isFiniteNumber(item.remaining_s)
    ) {
      entries.push({
        fault: item.fault,
        name: item.name,
        code: item.code,
        remainingS: item.remaining_s,
      });
    }
  }
  return entries;
}

function parseBuild(raw: unknown): BuildView | null {
  if (!isRecord(raw) || raw.unavailable === true) return null;
  if (typeof raw.version !== "string" || typeof raw.commit !== "string") {
    return null;
  }
  return { version: raw.version, commit: raw.commit };
}

/** Extract non-phase telemetry blocks defensively, tolerating missing/unavailable blocks. */
export function telemetryViewFromSnapshot(
  data: Unchecked<Schemas["TelemetryData"]>,
): TelemetryView {
  const origin =
    data.data_origin === "measured" || data.data_origin === "simulated"
      ? data.data_origin
      : null;
  return {
    dataOrigin: origin,
    safeHold: parseSafeHold(data.safe_hold),
    supervision: parseSupervision(data.supervision),
    simFaults: parseSimFaults(data.sim_faults),
    build: parseBuild(data.build),
  };
}
