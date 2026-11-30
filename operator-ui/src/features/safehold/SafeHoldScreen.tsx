import { MISSING } from "../../shared/format";
import { useI18n } from "../../shared/i18n/I18nProvider";
import type { SafeHoldView } from "../phase/telemetryView";

interface SafeHoldScreenProps {
  safeHold: SafeHoldView;
  onAck: () => Promise<void>;
  onConfirmOut: () => Promise<void>;
  onConfirmIn: () => Promise<void>;
}

/** Acceptance checklist and connector-in-inlet prompt during SAFE_HOLD (REQ-MIS-016, REQ-MIS-020). */
export function SafeHoldScreen({
  safeHold,
  onAck,
  onConfirmOut,
  onConfirmIn,
}: SafeHoldScreenProps) {
  const { t } = useI18n();
  const canAck = safeHold.failed.length === 0 && !safeHold.connectorInInlet;
  const showConnectorAlert =
    safeHold.connectorInInlet || safeHold.connectorReason !== null;

  return (
    <section
      className="panel safehold-panel"
      aria-labelledby="safehold-heading"
    >
      <h2 id="safehold-heading">{t("hmi.safehold.title")}</h2>
      <dl className="kv-list">
        <div className="kv-item">
          <dt>{t("hmi.safehold.reason")}</dt>
          <dd>{safeHold.reason ?? MISSING}</dd>
        </div>
        <div className="kv-item">
          <dt>{t("hmi.safehold.checklist")}</dt>
          <dd>
            {safeHold.acknowledged
              ? t("hmi.safehold.acknowledged")
              : t("hmi.safehold.pending")}
          </dd>
        </div>
      </dl>

      {showConnectorAlert && (
        <div className="alert-box">
          <h3>{t("hmi.safehold.connector_question")}</h3>
          {safeHold.connectorReason && <p>{t(safeHold.connectorReason)}</p>}
          <div className="action-row">
            <button
              type="button"
              onClick={() => {
                void onConfirmOut();
              }}
            >
              {t("hmi.safehold.confirm_out")}
            </button>
            <button
              type="button"
              onClick={() => {
                void onConfirmIn();
              }}
            >
              {t("hmi.safehold.confirm_in")}
            </button>
          </div>
        </div>
      )}

      <div className="checklist-grid">
        <div>
          <h3>{t("hmi.safehold.failed")}</h3>
          {safeHold.failed.length === 0 ? (
            <p className="muted">{MISSING}</p>
          ) : (
            <ul className="check-list">
              {safeHold.failed.map((code) => (
                <li key={code} className="check-fail">
                  <code>{code}</code> — {t(code)}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h3>{t("hmi.safehold.passed")}</h3>
          {safeHold.passed.length === 0 ? (
            <p className="muted">{MISSING}</p>
          ) : (
            <ul className="check-list">
              {safeHold.passed.map((code) => (
                <li key={code} className="check-pass">
                  <code>{code}</code> — {t(code)}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="action-row">
        <button
          type="button"
          className="primary-button"
          disabled={!canAck}
          onClick={() => {
            void onAck();
          }}
        >
          {t("hmi.safehold.ack")}
        </button>
      </div>
    </section>
  );
}
