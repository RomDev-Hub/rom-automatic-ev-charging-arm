import { MISSING } from "../../shared/format";
import { useI18n } from "../../shared/i18n/I18nProvider";
import type { TelemetryView } from "../phase/telemetryView";

/** Camera mount poses & calibration view; omits any on-device training controls (REQ-HMI-056). */
export function CamerasView() {
  const { t } = useI18n();
  return (
    <section className="panel" aria-labelledby="cameras-heading">
      <h2 id="cameras-heading">{t("hmi.cameras.heading")}</h2>
      <p className="muted">{t("hmi.cameras.policy_note")}</p>
      <p>{MISSING}</p>
    </section>
  );
}

/** Arm kinematics and joint monitor view. */
export function ArmView() {
  const { t } = useI18n();
  return (
    <section className="panel" aria-labelledby="arm-heading">
      <h2 id="arm-heading">{t("hmi.arm.heading")}</h2>
      <p className="muted">{t("hmi.arm.policy_note")}</p>
      <p>{MISSING}</p>
    </section>
  );
}

/** Raw telemetry blocks readiness view, showing '—' when a block is unavailable. */
export function MachineStatusView({ telemetry }: { telemetry: TelemetryView }) {
  const { t } = useI18n();
  return (
    <section className="panel" aria-labelledby="machine-heading">
      <h2 id="machine-heading">{t("hmi.machine.heading")}</h2>
      <p className="muted">{t("hmi.machine.unavailable_note")}</p>
      <dl className="kv-list">
        <div className="kv-item">
          <dt>safe_hold</dt>
          <dd>
            {telemetry.safeHold ? String(telemetry.safeHold.active) : MISSING}
          </dd>
        </div>
        <div className="kv-item">
          <dt>supervision</dt>
          <dd>
            {telemetry.supervision ? telemetry.supervision.level : MISSING}
          </dd>
        </div>
        <div className="kv-item">
          <dt>sim_faults</dt>
          <dd>
            {telemetry.simFaults ? String(telemetry.simFaults.length) : MISSING}
          </dd>
        </div>
        <div className="kv-item">
          <dt>devices / motion / lot / perception</dt>
          <dd>{MISSING}</dd>
        </div>
      </dl>
    </section>
  );
}

/** Parking bays and EV catalogue summary view. */
export function StationView() {
  const { t } = useI18n();
  return (
    <section className="panel" aria-labelledby="station-heading">
      <h2 id="station-heading">{t("hmi.station.heading")}</h2>
      <p>{MISSING}</p>
    </section>
  );
}

/** Build version, commit hash and live data origin. */
export function AboutView({ telemetry }: { telemetry: TelemetryView }) {
  const { t } = useI18n();
  const originLabel =
    telemetry.dataOrigin === "measured"
      ? t("hmi.about.origin_measured")
      : telemetry.dataOrigin === "simulated"
        ? t("hmi.about.origin_simulated")
        : MISSING;

  return (
    <section className="panel" aria-labelledby="about-heading">
      <h2 id="about-heading">{t("hmi.about.heading")}</h2>
      <dl className="kv-list">
        <div className="kv-item">
          <dt>{t("hmi.about.build_version")}</dt>
          <dd>{telemetry.build ? telemetry.build.version : MISSING}</dd>
        </div>
        <div className="kv-item">
          <dt>{t("hmi.about.build_commit")}</dt>
          <dd>{telemetry.build ? telemetry.build.commit : MISSING}</dd>
        </div>
        <div className="kv-item">
          <dt>{t("hmi.about.data_origin")}</dt>
          <dd>{originLabel}</dd>
        </div>
      </dl>
    </section>
  );
}
