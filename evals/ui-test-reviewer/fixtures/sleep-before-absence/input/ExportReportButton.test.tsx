import { describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../test/renderWithProviders";
import { ExportReportButton, type ExportReportButtonProps } from "./ExportReportButton";
import { aHeldExport } from "./aHeldExport";

const REPORT_NAME = "monthly-sales";
const EXPORTED_REPORT = "month,total";

function renderButton(props: Partial<ExportReportButtonProps>) {
  return renderWithProviders(
    <ExportReportButton reportName={REPORT_NAME} requestExport={async () => EXPORTED_REPORT} saveFile={vi.fn()} {...props} />
  );
}

describe("ExportReportButton", () => {
  it("saves a file named after the report when the export finishes", async () => {
    const saveFile = vi.fn();
    const heldExport = aHeldExport();
    const user = userEvent.setup();
    renderButton({ reportName: REPORT_NAME, requestExport: heldExport.requestExport, saveFile });
    await user.click(screen.getByRole("button", { name: "Export report" }));

    heldExport.release(EXPORTED_REPORT);

    await waitFor(() => expect(saveFile).toHaveBeenCalledWith(`${REPORT_NAME}.csv`, EXPORTED_REPORT));
  });

  it("saves no file when the page is left before the export finishes", async () => {
    const saveFile = vi.fn();
    const heldExport = aHeldExport();
    const user = userEvent.setup();
    const { unmount } = renderButton({ requestExport: heldExport.requestExport, saveFile });
    await user.click(screen.getByRole("button", { name: "Export report" }));
    unmount();

    heldExport.release(EXPORTED_REPORT);
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(saveFile).not.toHaveBeenCalled();
  });

  it("shows an error when the export fails", async () => {
    const user = userEvent.setup();
    renderButton({ requestExport: () => Promise.reject(new Error("unavailable")) });

    await user.click(screen.getByRole("button", { name: "Export report" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("The export failed. Try again.");
  });
});
