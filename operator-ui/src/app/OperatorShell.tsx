import { useEffect, useState } from "react";
import { PhaseHeader } from "../features/phase/PhaseHeader";
import { ConnectorStuckModal } from "../features/safehold/ConnectorStuckModal";
import { StopButton } from "../features/stop/StopButton";
import { DiagnosticsView } from "../features/views/DiagnosticsView";
import { OverviewView } from "../features/views/OverviewView";
import {
  AboutView,
  ArmView,
  CamerasView,
  MachineStatusView,
  StationView,
} from "../features/views/StationViews";
import { MISSING } from "../shared/format";
import { useI18n } from "../shared/i18n/I18nProvider";
import { LocaleSwitch } from "../shared/i18n/LocaleSwitch";
import { Toast } from "../shared/Toast";
import type { OperatorState, OperatorStore } from "./operatorStore";

type ViewId =
  | "overview"
  | "cameras"
  | "arm"
  | "diagnostics"
  | "machine"
  | "station"
  | "about";

interface NavItem {
  id: ViewId;
  labelKey: string;
}

const NAV_ITEMS: readonly NavItem[] = [
  { id: "overview", labelKey: "hmi.nav.overview" },
  { id: "cameras", labelKey: "hmi.nav.cameras" },
  { id: "arm", labelKey: "hmi.nav.arm" },
  { id: "diagnostics", labelKey: "hmi.nav.diagnostics" },
  { id: "machine", labelKey: "hmi.nav.machine" },
  { id: "station", labelKey: "hmi.nav.station" },
  { id: "about", labelKey: "hmi.nav.about" },
];

const SHORTCUT_VIEWS: readonly ViewId[] = [
  "overview",
  "cameras",
  "arm",
  "diagnostics",
  "machine",
  "station",
];

interface OperatorShellProps {
  state: OperatorState;
  username: string;
  store: OperatorStore;
}

/** Frame of every view after sign-in: phases, supervision badge, Hold/Resume, Stop and views. */
export function OperatorShell({ state, username, store }: OperatorShellProps) {
  const { t } = useI18n();
  const [activeView, setActiveView] = useState<ViewId>("overview");
  const supervision = state.telemetry.supervision;
  const supClass = supervision
    ? `supervision-badge supervision-badge--${supervision.level.toLowerCase()}`
    : "supervision-badge";

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      const target = event.target;
      if (
        target instanceof HTMLInputElement ||
        target instanceof HTMLSelectElement ||
        target instanceof HTMLTextAreaElement ||
        (target instanceof HTMLElement && target.isContentEditable)
      ) {
        return;
      }
      if (
        event.key === " " &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.altKey
      ) {
        event.preventDefault();
        void store.hold();
        return;
      }
      if (event.key === "Escape" && event.shiftKey) {
        event.preventDefault();
        void store.stop();
        return;
      }
      const nextView =
        !event.ctrlKey &&
        !event.metaKey &&
        !event.altKey &&
        event.key >= "1" &&
        event.key <= "6"
          ? SHORTCUT_VIEWS[Number(event.key) - 1]
          : undefined;
      if (nextView !== undefined) {
        setActiveView(nextView);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [store]);

  return (
    <div className="shell">
      <header className="shell-header">
        <PhaseHeader
          phase={state.phase}
          channel={state.channel}
          telemetryHz={state.telemetryHz}
        />
        <div className="shell-session">
          <span className={supClass}>
            {supervision
              ? t(`hmi.supervision.level.${supervision.level.toLowerCase()}`)
              : MISSING}
          </span>
          <button
            type="button"
            onClick={() => {
              void store.hold();
            }}
          >
            {t("hmi.hold.label")}
          </button>
          <button
            type="button"
            onClick={() => {
              void store.resume();
            }}
          >
            {t("hmi.resume.label")}
          </button>
          <StopButton command={state.commands.latest} onStop={store.stop} />
          <span>{username}</span>
          <LocaleSwitch />
          <button
            type="button"
            onClick={() => {
              void store.signOut();
            }}
          >
            {t("hmi.session.logout")}
          </button>
        </div>
      </header>
      <nav className="shell-nav" aria-label={t("hmi.nav.overview")}>
        {NAV_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={
              activeView === item.id ? "nav-tab nav-tab--active" : "nav-tab"
            }
            aria-current={activeView === item.id ? "page" : undefined}
            onClick={() => {
              setActiveView(item.id);
            }}
          >
            {t(item.labelKey)}
          </button>
        ))}
      </nav>
      <main className="shell-main">
        {activeView === "overview" && (
          <OverviewView
            phase={state.phase}
            telemetry={state.telemetry}
            onAckSafeHold={store.ackSafeHold}
            onConfirmOut={store.confirmConnectorOut}
            onConfirmIn={store.confirmConnectorIn}
          />
        )}
        {activeView === "cameras" && <CamerasView />}
        {activeView === "arm" && <ArmView />}
        {activeView === "diagnostics" && (
          <DiagnosticsView
            dataOrigin={state.telemetry.dataOrigin}
            simFaults={state.telemetry.simFaults}
            onInjectFault={store.injectFault}
            onClearFault={store.clearFault}
          />
        )}
        {activeView === "machine" && (
          <MachineStatusView telemetry={state.telemetry} />
        )}
        {activeView === "station" && <StationView />}
        {activeView === "about" && <AboutView telemetry={state.telemetry} />}
      </main>
      {state.phase.current === "CONNECTOR_STUCK" && (
        <ConnectorStuckModal onAckStuck={store.ackStuck} />
      )}
      <Toast toast={state.toast} onDismiss={store.dismissToast} />
    </div>
  );
}
