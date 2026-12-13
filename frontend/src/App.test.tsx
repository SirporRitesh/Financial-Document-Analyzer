import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import App from "./App";
// App loads this lazily; importing it here keeps that first load out of the tests' timeouts.
import "./ReportView";
import { json, mockApi, report } from "./test/mockApi";

const pdf = (name = "annual.pdf", body = "%PDF-1.7 hello", type = "application/pdf") =>
  new File([body], name, { type });

async function openUpload() {
  const user = userEvent.setup({ applyAccept: false });
  render(<App />);
  await user.click(screen.getByRole("button", { name: "Upload a report" }));
  return { user, dialog: screen.getByRole("dialog") };
}

describe("library and detail", () => {
  it("lists reports with their headline badges", async () => {
    mockApi();
    render(<App />);

    const row = await screen.findByRole("link", { name: /Example Corp/ });

    expect(row).toHaveTextContent("EXM");
    expect(row).toHaveTextContent("FY2025");
    expect(row).toHaveTextContent("$1.2B");
    expect(row).toHaveTextContent("+20.0%");
    expect(row).toHaveTextContent("1 high risk");
  });

  it("opens a report with summary, metrics and risks sorted by severity", async () => {
    mockApi();
    const user = userEvent.setup();
    render(<App />);

    await user.click(await screen.findByRole("link", { name: /Example Corp/ }));

    expect(await screen.findByRole("heading", { level: 2, name: "Example Corp" })).toBeVisible();
    expect(screen.getByText("Revenue grew.")).toBeVisible();
    expect(screen.getByRole("link", { name: /sec\.gov/ })).toHaveAttribute("href", report.source_url);
    const risks = within(screen.getByRole("list", { name: "Risks" })).getAllByRole("listitem");
    expect(risks.map((r) => r.textContent)).toEqual([
      expect.stringContaining("High"),
      expect.stringContaining("Low"),
    ]);
    expect(screen.getByRole("figure", { name: /Current and prior year/ })).toBeVisible();
    expect(screen.getByRole("figure", { name: /Cash in and out/ })).toBeVisible();
  });

  it("explains a missing report", async () => {
    mockApi();
    window.location.hash = "#/reports/99";
    render(<App />);

    expect(await screen.findByRole("alert")).toHaveTextContent("This report isn't available");
  });

  it("offers a retry when the list cannot load", async () => {
    mockApi();
    let failures = 1;
    const real = fetch;
    globalThis.fetch = ((...args: Parameters<typeof fetch>) =>
      failures-- > 0 ? Promise.reject(new TypeError("offline")) : real(...args)) as typeof fetch;
    const user = userEvent.setup();
    render(<App />);

    await user.click(await screen.findByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("link", { name: /Example Corp/ })).toBeVisible();
  });

  it("links the CSV export as a download", async () => {
    mockApi();
    render(<App />);

    const link = screen.getByRole("link", { name: "Download metrics CSV" });

    expect(link).toHaveAttribute("href", "/api/export/metrics.csv");
    expect(link).toHaveAttribute("download", "metrics.csv");
  });
});

describe("upload", () => {
  it("says where the file goes before one is chosen", async () => {
    mockApi();
    const { dialog } = await openUpload();

    expect(dialog).toHaveTextContent("Google Gemini");
    expect(dialog).toHaveTextContent("The file itself is never stored");
    expect(within(dialog).getByRole("button", { name: "Analyze report" })).toBeDisabled();
  });

  it.each([
    ["a text file", pdf("notes.txt", "hi", "text/plain"), "Choose a PDF file."],
    ["a renamed file", pdf("fake.pdf", "not a pdf"), "That file isn't a PDF."],
    ["a huge file", pdf("big.pdf", "%PDF-" + "x".repeat(10 * 1024 * 1024)), "over 10 MB"],
  ])("rejects %s without sending it", async (_, file, message) => {
    const fetchMock = mockApi();
    const { user, dialog } = await openUpload();

    await user.upload(within(dialog).getByLabelText("PDF file"), file);

    expect(await within(dialog).findByRole("alert")).toHaveTextContent(message);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(0);
  });

  it("sends the PDF and opens the new report", async () => {
    mockApi();
    const { user, dialog } = await openUpload();

    await user.upload(within(dialog).getByLabelText("PDF file"), pdf());
    await user.click(await within(dialog).findByRole("button", { name: "Analyze report", }));

    expect(await screen.findByRole("heading", { level: 2, name: "Example Corp" })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it.each([
    [429, "You have reached your daily analysis limit.", "daily limit"],
    [429, "The daily analysis limit has been reached.", "used up for today"],
    [502, "Traceback: secret", "couldn't read this report"],
    [503, "The analysis service is over quota. Please try again later.", "out of quota"],
    [503, "Analysis is not configured.", "isn't set up"],
    [503, "Analysis is not configured correctly.", "isn't set up"],
    [
      503,
      "Upstream Gemini API (gemini-3.6-flash) is temporarily unavailable due to high demand (503). Please retry shortly or browse the pre-seeded reports.",
      "Upstream Gemini API (gemini-3.6-flash) is temporarily unavailable",
    ],
    [413, "Request body too large.", "over 10 MB"],
    [400, "Encrypted PDFs are not supported.", "Encrypted PDFs are not supported."],
    [500, "Traceback: secret", "Something went wrong"],
  ])("turns a %s (%s) into plain advice", async (status, detail, message) => {
    mockApi(() => json({ detail }, status));
    const { user, dialog } = await openUpload();

    await user.upload(within(dialog).getByLabelText("PDF file"), pdf());
    await user.click(await within(dialog).findByRole("button", { name: "Analyze report" }));

    const alert = await within(dialog).findByRole("alert");
    expect(alert).toHaveTextContent(message);
    expect(alert).not.toHaveTextContent("Traceback");
  });
});
