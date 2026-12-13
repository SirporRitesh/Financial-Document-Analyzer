export type Severity = "high" | "medium" | "low";

export interface Metric {
  name: string;
  category: string;
  value: number;
  unit: string;
  yoy_change_pct: number | null;
  source_page: number | null;
}
export interface Risk {
  category: string;
  severity: Severity;
  summary: string;
}
export interface CashflowItem {
  label: string;
  amount: number;
  direction: "inflow" | "outflow";
}
export interface ReportSummary {
  id: number;
  company_name: string;
  ticker: string | null;
  fiscal_period: string;
  is_demo: boolean;
  source_url: string | null;
  created_at: string;
  headline: Pick<Metric, "name" | "value" | "unit" | "yoy_change_pct"> | null;
  risk_counts: Record<Severity, number>;
}
export interface ReportDetail extends ReportSummary {
  executive_summary: string;
  model: string | null;
  metrics: Metric[];
  risks: Risk[];
  cashflow_items: CashflowItem[];
}

export const CSV_URL = "/api/export/metrics.csv";
export const MAX_PDF_BYTES = 10 * 1024 * 1024;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(`request failed with ${status}`);
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, typeof body?.detail === "string" ? body.detail : "");
  }
  return response.json();
}

export const listReports = async () =>
  (await request<{ items: ReportSummary[] }>("/api/reports?limit=100")).items;

export const getReport = (id: number) => request<ReportDetail>(`/api/reports/${id}`);

export function analyze(file: File) {
  const form = new FormData();
  // The server never needs the real filename, so it isn't sent.
  form.append("file", new File([file], "report.pdf", { type: "application/pdf" }));
  return request<ReportDetail>("/api/analyze", { method: "POST", body: form });
}

/** Why a chosen file can't be uploaded, or null. The server checks all of this again. */
export async function checkPdf(file: File): Promise<string | null> {
  if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
    return "Choose a PDF file.";
  }
  if (file.size > MAX_PDF_BYTES) return "That file is over 10 MB. Try a smaller PDF.";
  if ((await file.slice(0, 5).text()) !== "%PDF-") return "That file isn't a PDF.";
  return null;
}

// Only these server messages are shown word for word.
const PDF_PROBLEMS = [
  "Only PDF files are allowed.",
  "The PDF could not be read.",
  "Encrypted PDFs are not supported.",
  "The PDF has too many pages.",
];

export function uploadErrorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) {
    return "Couldn't reach the server. Check your connection and try again.";
  }
  const { status, detail } = error;
  if (status === 400 && PDF_PROBLEMS.includes(detail)) return detail;
  if (status === 413) return "That file is over 10 MB. Try a smaller PDF.";
  if (status === 429) {
    return detail.startsWith("You have")
      ? "You've reached your daily limit of analyses. It resets at midnight UTC."
      : "This demo's analyses are used up for today. They reset at midnight UTC.";
  }
  if (status === 502) {
    return "The analysis service couldn't read this report. Try again, or try a different PDF.";
  }
  if (status === 503) {
    // Written by our server; it names the overloaded model and what to do next.
    if (detail.startsWith("Upstream Gemini API")) return detail;
    return detail.includes("quota")
      ? "The analysis service is out of quota right now. Try again later. The sample reports still work."
      : "Analysis isn't set up on this server. The sample reports still work.";
  }
  return "Something went wrong on our side. Try again.";
}
