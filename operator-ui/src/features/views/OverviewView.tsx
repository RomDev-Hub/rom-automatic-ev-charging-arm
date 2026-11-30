import { MISSING } from "../../shared/format";
import { useI18n } from "../../shared/i18n/I18nProvider";
import type { PhaseView } from "../phase/phaseView";
import type { TelemetryView } from "../phase/telemetryView";
import { SafeHoldScreen } from "../safehold/SafeHoldScreen";

interface OverviewViewProps {
  phase: PhaseView;
  telemetry: TelemetryView;
  onAckSafeHold: () => Promise<void>;
  onConfirmOut: () => Promise<void>;
  onConfirmIn: () => Promise<void>;
}

function formatNumber(
  locale: string,
  value: number | null,
  digits = 2,
  suffix = "",
): string {
  if (value === null || !Number.isFinite(value)) return MISSING;
  const formatted = new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
  return suffix ? `${formatted} ${suffix}` : formatted;
}

/** Bay overview: supervision clearances plus interactive SAFE_HOLD acceptance card. */
export function OverviewView({
  phase,
  telemetry,
  onAckSafeHold,
  onConfirmOut,
  onConfirmIn,
}: OverviewViewProps) {
  const { locale, t } = useI18n();
  const sup = telemetry.supervision;

  return (
    <div className="view-stack">
      <section className="panel" aria-labelledby="overview-heading">
        <h2 id="overview-heading">{t("hmi.overview.heading")}</h2>
        <dl className="kv-list">
          <div className="kv-item">
            <dt>{t("hmi.supervision.label")}</dt>
            <dd>
              {sup
                ? t(`hmi.supervision.level.${sup.level.toLowerCase()}`)
                : MISSING}
            </dd>
          </div>
          <div className="kv-item">
            <dt>{t("hmi.supervision.speed")}</dt>
            <dd>{sup ? formatNumber(locale, sup.speedFactor, 2) : MISSING}</dd>
          </div>
          <div className="kv-item">
            <dt>{t("hmi.supervision.person_clearance")}</dt>
            <dd>
              {sup
                ? formatNumber(locale, sup.personClearanceM, 2, "m")
                : MISSING}
            </dd>
          </div>
          <div className="kv-item">
            <dt>{t("hmi.supervision.body_clearance")}</dt>
            <dd>
              {sup ? formatNumber(locale, sup.bodyClearanceM, 2, "m") : MISSING}
            </dd>
          </div>
        </dl>
      </section>

      {phase.current === "SAFE_HOLD" && telemetry.safeHold && (
        <SafeHoldScreen
          safeHold={telemetry.safeHold}
          onAck={onAckSafeHold}
          onConfirmOut={onConfirmOut}
          onConfirmIn={onConfirmIn}
        />
      )}
    </div>
  );
}
