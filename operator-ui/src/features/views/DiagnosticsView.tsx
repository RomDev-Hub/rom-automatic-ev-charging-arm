import { useState } from "react";
import { MISSING } from "../../shared/format";
import { useI18n } from "../../shared/i18n/I18nProvider";
import type { SimFaultItemView } from "../phase/telemetryView";

export interface SimFaultOption {
  fault: string;
  name: string;
  code: string;
}

export const SIM_FAULT_CATALOG: readonly SimFaultOption[] = [
  { fault: "F01", name: "CAMERA_DROPOUT", code: "sim.fault.camera_dropout" },
  { fault: "F02", name: "SUN_GLARE", code: "sim.fault.sun_glare" },
  { fault: "F03", name: "LENS_BLUR", code: "sim.fault.lens_blur" },
  { fault: "F04", name: "CALIB_DRIFT", code: "sim.fault.calib_drift" },
  { fault: "F05", name: "PORT_VIBRATION", code: "sim.fault.port_vibration" },
  { fault: "F06", name: "FLAP_STUCK", code: "sim.fault.flap_stuck" },
  { fault: "F07", name: "FORCE_OVERLOAD", code: "sim.fault.force_overload" },
  { fault: "F08", name: "CP_WIRE_FAULT", code: "sim.fault.cp_wire_fault" },
  { fault: "F09", name: "LOCK_PIN_JAM", code: "sim.fault.lock_pin_jam" },
  { fault: "F10", name: "UNLOCK_JAM", code: "sim.fault.unlock_jam" },
  { fault: "F11", name: "INLET_OVERHEAT", code: "sim.fault.inlet_overheat" },
  { fault: "F12", name: "HUMAN_INTRUSION", code: "sim.fault.human_intrusion" },
  { fault: "F13", name: "CONTACTOR_WELD", code: "sim.fault.contactor_weld" },
];

interface DiagnosticsViewProps {
  dataOrigin: "measured" | "simulated" | null;
  simFaults: readonly SimFaultItemView[] | null;
  onInjectFault: (fault: string, durationS?: number) => Promise<void>;
  onClearFault: (fault?: string) => Promise<void>;
}

/** SIL fault injection and live fault list; injection disabled on measured hardware (REQ-SIM-016). */
export function DiagnosticsView({
  dataOrigin,
  simFaults,
  onInjectFault,
  onClearFault,
}: DiagnosticsViewProps) {
  const { locale, t } = useI18n();
  const [selectedFault, setSelectedFault] = useState(
    SIM_FAULT_CATALOG[0]?.fault ?? "F01",
  );
  const [durationText, setDurationText] = useState("10");
  const isSimulated = dataOrigin === "simulated";
  const faults = simFaults ?? [];

  function handleInject() {
    const parsed = Number(durationText);
    const duration = Number.isFinite(parsed) && parsed > 0 ? parsed : undefined;
    void onInjectFault(selectedFault, duration);
  }

  return (
    <div className="view-stack">
      <section className="panel" aria-labelledby="diag-heading">
        <h2 id="diag-heading">{t("hmi.diag.heading")}</h2>

        {dataOrigin === "measured" ? (
          <p className="muted">{t("hmi.diag.real_adapter_note")}</p>
        ) : isSimulated ? (
          <div className="action-row">
            <label className="inline-field">
              <span>{t("hmi.diag.fault_select")}</span>
              <select
                aria-label={t("hmi.diag.fault_select")}
                value={selectedFault}
                onChange={(event) => {
                  setSelectedFault(event.target.value);
                }}
              >
                {SIM_FAULT_CATALOG.map((item) => (
                  <option key={item.fault} value={item.fault}>
                    {`${item.fault} — ${t(item.code)}`}
                  </option>
                ))}
              </select>
            </label>
            <label className="inline-field">
              <span>{t("hmi.diag.fault_duration")}</span>
              <input
                type="number"
                min="1"
                step="1"
                aria-label={t("hmi.diag.fault_duration")}
                value={durationText}
                onChange={(event) => {
                  setDurationText(event.target.value);
                }}
              />
            </label>
            <button
              type="button"
              className="primary-button"
              onClick={handleInject}
            >
              {t("hmi.diag.fault_inject")}
            </button>
            <button
              type="button"
              onClick={() => {
                void onClearFault("*");
              }}
            >
              {t("hmi.diag.fault_clear_all")}
            </button>
          </div>
        ) : (
          <p className="muted">{MISSING}</p>
        )}

        <h3>{t("hmi.diag.fault_active")}</h3>
        {faults.length === 0 ? (
          <p className="muted">{t("hmi.diag.fault_none")}</p>
        ) : (
          <ul className="check-list">
            {faults.map((item) => (
              <li key={item.fault} className="fault-row">
                <span>
                  <code>{item.fault}</code> ({item.name}) — {t(item.code)} —{" "}
                  {t("hmi.phase.seconds", {
                    seconds: new Intl.NumberFormat(locale, {
                      minimumFractionDigits: 1,
                      maximumFractionDigits: 1,
                    }).format(item.remainingS),
                  })}
                </span>
                {isSimulated && (
                  <button
                    type="button"
                    onClick={() => {
                      void onClearFault(item.fault);
                    }}
                  >
                    {t("hmi.diag.fault_clear")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
