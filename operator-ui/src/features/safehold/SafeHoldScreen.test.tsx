import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../../shared/i18n/I18nProvider";
import { ConnectorStuckModal } from "./ConnectorStuckModal";
import { SafeHoldScreen } from "./SafeHoldScreen";

describe("SafeHoldScreen", () => {
  it("disables ack until failed checks are cleared and connector is confirmed out", () => {
    const onAck = vi.fn().mockResolvedValue(undefined);
    const onConfirmOut = vi.fn().mockResolvedValue(undefined);
    const onConfirmIn = vi.fn().mockResolvedValue(undefined);

    const { rerender } = render(
      <I18nProvider>
        <SafeHoldScreen
          safeHold={{
            active: true,
            reason: "boot",
            passed: ["chk.motion_port"],
            failed: ["chk.calib"],
            acknowledged: false,
            connectorInInlet: true,
            connectorReason: "safehold.crash_plugged",
          }}
          onAck={onAck}
          onConfirmOut={onConfirmOut}
          onConfirmIn={onConfirmIn}
        />
      </I18nProvider>,
    );

    const ackButton = screen.getByRole("button", {
      name: "Nghiệm thu rời SAFE_HOLD",
    });
    expect((ackButton as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByText(/chk\.calib/)).not.toBeNull();

    fireEvent.click(
      screen.getByRole("button", { name: "Xác nhận đầu sạc đã ra ngoài" }),
    );
    expect(onConfirmOut).toHaveBeenCalledTimes(1);

    fireEvent.click(
      screen.getByRole("button", {
        name: "Đầu sạc còn trong cổng (Rút an toàn)",
      }),
    );
    expect(onConfirmIn).toHaveBeenCalledTimes(1);

    rerender(
      <I18nProvider>
        <SafeHoldScreen
          safeHold={{
            active: true,
            reason: "boot",
            passed: ["chk.motion_port", "chk.calib"],
            failed: [],
            acknowledged: false,
            connectorInInlet: false,
            connectorReason: null,
          }}
          onAck={onAck}
          onConfirmOut={onConfirmOut}
          onConfirmIn={onConfirmIn}
        />
      </I18nProvider>,
    );

    const enabledAck = screen.getByRole("button", {
      name: "Nghiệm thu rời SAFE_HOLD",
    });
    expect((enabledAck as HTMLButtonElement).disabled).toBe(false);
    fireEvent.click(enabledAck);
    expect(onAck).toHaveBeenCalledTimes(1);
  });
});

describe("ConnectorStuckModal", () => {
  it("invokes ack_stuck when operator confirms safe removal", () => {
    const onAckStuck = vi.fn().mockResolvedValue(undefined);
    render(
      <I18nProvider>
        <ConnectorStuckModal onAckStuck={onAckStuck} />
      </I18nProvider>,
    );

    expect(screen.getByRole("dialog")).not.toBeNull();
    fireEvent.click(
      screen.getByRole("button", { name: "Xác nhận đã gỡ đầu sạc an toàn" }),
    );
    expect(onAckStuck).toHaveBeenCalledTimes(1);
  });
});
