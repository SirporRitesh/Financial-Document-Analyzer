import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

/** A one-page blank PDF with a correct cross-reference table. */
function tinyPdf() {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 72 72] >>",
  ];
  let body = "%PDF-1.4\n";
  const offsets = objects.map((object, i) => {
    const at = body.length;
    body += `${i + 1} 0 obj\n${object}\nendobj\n`;
    return String(at).padStart(10, "0");
  });
  const xref = body.length;
  body += `xref\n0 4\n0000000000 65535 f \n${offsets.map((o) => `${o} 00000 n \n`).join("")}`;
  body += `trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(body);
}

test("browse a sample report and see its charts", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");

  await expect(page.getByRole("link", { name: /Sample 10-K/ })).toHaveCount(4);
  await page.getByRole("link", { name: /Apple Inc\./ }).click();

  await expect(page.getByRole("heading", { level: 2, name: "Apple Inc." })).toBeVisible();
  const comparison = page.getByRole("figure", { name: "Current and prior year" });
  // Six USD-million metrics, each with a current and a prior bar.
  await expect(comparison.locator(".recharts-bar-rectangle path")).toHaveCount(12);
  const cash = page.getByRole("figure", { name: "Cash in and out" });
  await expect(cash.locator(".recharts-bar-rectangle path")).toHaveCount(4);
  // Drawn, not just present: the longest bar spans most of the plot.
  const widest = await cash.locator(".recharts-bar-rectangle path").first().boundingBox();
  expect(widest?.width).toBeGreaterThan(300);
  await expect(cash.getByText("$145.1B")).toBeVisible();
  await expect(page.getByRole("list", { name: "Risks" }).getByRole("listitem")).toHaveCount(4);
  expect(errors).toEqual([]);
});

test("download the metrics CSV", async ({ page }) => {
  await page.goto("/");

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Download metrics CSV" }).click(),
  ]);

  expect(download.suggestedFilename()).toBe("metrics.csv");
  const lines = (await readFile(await download.path(), "utf8")).trim().split(/\r?\n/);
  expect(lines[0]).toContain("report_id,company_name,ticker,fiscal_period");
  expect(lines).toHaveLength(28); // header and 27 sample metrics
});

test("reject a bad file, then upload a PDF that only this browser can see", async ({
  page,
  browser,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Upload a report" }).click();
  const dialog = page.getByRole("dialog");
  const input = dialog.getByLabel("PDF file");

  await input.setInputFiles({
    name: "fake.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("not a pdf"),
  });
  await expect(dialog.getByRole("alert")).toHaveText("That file isn't a PDF.");
  await expect(dialog.getByRole("button", { name: "Analyze report" })).toBeDisabled();

  await input.setInputFiles({ name: "ok.pdf", mimeType: "application/pdf", buffer: tinyPdf() });
  await dialog.getByRole("button", { name: "Analyze report" }).click();

  await expect(page.getByRole("heading", { level: 2, name: "Uploaded Example Inc." })).toBeVisible();
  await page.getByRole("link", { name: "Back to all reports" }).click();
  await expect(page.getByRole("link", { name: /Your upload/ })).toHaveCount(1);

  const stranger = await browser.newPage();
  await stranger.goto("/");
  await expect(stranger.getByRole("link", { name: /Sample 10-K/ })).toHaveCount(4);
  await expect(stranger.getByRole("link", { name: /Your upload/ })).toHaveCount(0);
  await stranger.close();
});

test("fits a phone screen", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await page.goto("/");

  for (const open of [async () => {}, () => page.getByRole("link", { name: /NVIDIA/ }).click()]) {
    await open();
    await expect(page.locator("main h2")).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  }
});
