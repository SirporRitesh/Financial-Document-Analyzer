import { vi } from "vitest";
import type { ReportDetail } from "../api";

export const report: ReportDetail = {
  id: 1,
  company_name: "Example Corp",
  ticker: "EXM",
  fiscal_period: "FY2025",
  is_demo: true,
  source_url: "https://www.sec.gov/Archives/example.htm",
  created_at: "2026-12-12T00:00:00",
  model: null,
  executive_summary: "Revenue grew.",
  headline: { name: "Revenue", value: 1200, unit: "USD millions", yoy_change_pct: 20 },
  risk_counts: { high: 1, medium: 0, low: 1 },
  metrics: [
    { name: "Revenue", category: "income_statement", value: 1200, unit: "USD millions", yoy_change_pct: 20, source_page: null },
    { name: "Net income", category: "income_statement", value: -40, unit: "USD millions", yoy_change_pct: -10, source_page: 4 },
    { name: "Diluted EPS", category: "income_statement", value: 2.5, unit: "USD per share", yoy_change_pct: null, source_page: null },
  ],
  risks: [
    { category: "market", severity: "low", summary: "Small risk." },
    { category: "supply_chain", severity: "high", summary: "Big risk." },
  ],
  cashflow_items: [
    { label: "Operating cash flow", amount: 300, direction: "inflow" },
    { label: "Capital expenditure", amount: 90, direction: "outflow" },
  ],
};

export function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

/** Replaces fetch. `analyze` answers POST /api/analyze. */
export function mockApi(analyze: () => Response | Promise<Response> = () => json(report, 201)) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === "POST") return analyze();
    if (url.startsWith("/api/reports/")) {
      return url.endsWith("/1") ? json(report) : json({ detail: "Report not found." }, 404);
    }
    return json({ items: [report] });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
