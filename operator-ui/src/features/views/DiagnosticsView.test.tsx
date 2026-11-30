import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../../shared/i18n/I18nProvider";
import { DiagnosticsView, SIM_FAULT_CATALOG } from "./DiagnosticsView";

describe("DiagnosticsView", () => {
  it("allows injecting F01-F13 faults and clearing them in simulated mode", () => {
    const onInjectFault = vi.fn().mockResolvedValue(undefined);
    const onClearFault = vi.fn().mockResolvedValue(undefined);

    expect(SIM_FAULT_CATALOG).toHaveLength(13);

    render(
      <I18nProvider>
        <DiagnosticsView
          dataOrigin="simulated"
          simFaults={[
            {
              fault: "F13",
              name: "CONTACTOR_WELD",
              code: "sim.fault.contactor_weld",
              remainingS: 12.5,
            },
          ]}
          onInjectFault={onInjectFault}
          onClearFault={onClearFault}
        />
      </I18nProvider>,
    );

    const select = screen.getByLabelText("Chọn mã lỗi giả lập (F01–F13)");
    fireEvent.change(select, { target: { value: "F13" } });
    fireEvent.change(screen.getByLabelText("Thời gian (s)"), {
      target: { value: "20" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Tiêm lỗi" }));
    expect(onInjectFault).toHaveBeenCalledWith("F13", 20);

    fireEvent.click(screen.getByRole("button", { name: "Xoá lỗi" }));
    expect(onClearFault).toHaveBeenCalledWith("F13");
  });

  it("hides fault injection controls when data origin is measured", () => {
    render(
      <I18nProvider>
        <DiagnosticsView
          dataOrigin="measured"
          simFaults={[]}
          onInjectFault={vi.fn().mockResolvedValue(undefined)}
          onClearFault={vi.fn().mockResolvedValue(undefined)}
        />
      </I18nProvider>,
    );

    expect(screen.queryByRole("button", { name: "Tiêm lỗi" })).toBeNull();
    expect(
      screen.queryByText(
        "Đang chạy với adapter thiết bị thật — tiêm lỗi giả lập bị khoá.",
      ),
    ).not.toBeNull();
  });
});
