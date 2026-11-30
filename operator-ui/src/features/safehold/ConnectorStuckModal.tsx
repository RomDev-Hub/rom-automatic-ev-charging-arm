import { useI18n } from "../../shared/i18n/I18nProvider";

interface ConnectorStuckModalProps {
  onAckStuck: () => Promise<void>;
}

/** Blocking operator acknowledgement modal when mission latches CONNECTOR_STUCK. */
export function ConnectorStuckModal({ onAckStuck }: ConnectorStuckModalProps) {
  const { t } = useI18n();
  return (
    <div className="modal-backdrop">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="stuck-dialog-title"
        className="modal-card"
      >
        <h2 id="stuck-dialog-title">{t("hmi.stuck.title")}</h2>
        <p>{t("hmi.stuck.description")}</p>
        <div className="action-row">
          <button
            type="button"
            className="primary-button"
            onClick={() => {
              void onAckStuck();
            }}
          >
            {t("hmi.stuck.ack")}
          </button>
        </div>
      </div>
    </div>
  );
}
