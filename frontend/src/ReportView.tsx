import { useCallback } from "react";
import { ApiError, getReport, type ReportDetail, type Severity } from "./api";
import { CashFlowChart, ComparisonChart, comparisonGroups } from "./Charts";
import { formatValue, formatYoy, humanize, priorValue } from "./format";
import { useLoad } from "./useLoad";
import YoyBadge from "./YoyBadge";

const RANK: Record<Severity, number> = { high: 0, medium: 1, low: 2 };
const ICON: Record<Severity, string> = { high: "▲", medium: "◆", low: "●" };

function Figures({ report }: { report: ReportDetail }) {
  return (
    <details>
      <summary>All figures as a table</summary>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Metric</th>
              <th scope="col">Value</th>
              <th scope="col">Prior year</th>
              <th scope="col">Change</th>
              <th scope="col">PDF page</th>
            </tr>
          </thead>
          <tbody>
            {report.metrics.map((m, i) => {
              const prior = priorValue(m.value, m.yoy_change_pct);
              return (
                <tr key={i}>
                  <th scope="row">{m.name}</th>
                  <td>{formatValue(m.value, m.unit)}</td>
                  <td>{prior === null ? "Not stated" : formatValue(prior, m.unit)}</td>
                  <td>{m.yoy_change_pct === null ? "Not stated" : formatYoy(m.yoy_change_pct)}</td>
                  <td>{m.source_page ?? "Not stated"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function Report({ report }: { report: ReportDetail }) {
  const risks = [...report.risks].sort((a, b) => RANK[a.severity] - RANK[b.severity]);
  return (
    <article>
      <h2 className="company">{report.company_name}</h2>
      <p className="muted meta">
        {report.ticker && <span>{report.ticker}</span>}
        <span>{report.fiscal_period}</span>
        {report.source_url?.startsWith("https://") && (
          <a href={report.source_url} target="_blank" rel="noreferrer">
            Read the filing on {new URL(report.source_url).hostname.replace(/^www\./, "")}
          </a>
        )}
      </p>

      <section className="panel summary" aria-labelledby="summary-h">
        <h3 id="summary-h">Executive summary</h3>
        <p>{report.executive_summary}</p>
      </section>

      {report.metrics.length > 0 && (
        <ul className="kpis" aria-label="Key figures">
          {report.metrics.map((m, i) => (
            <li key={i}>
              <span className="muted">{m.name}</span>
              <strong>{formatValue(m.value, m.unit)}</strong>
              <YoyBadge change={m.yoy_change_pct} />
            </li>
          ))}
        </ul>
      )}

      <div className="charts">
        {comparisonGroups(report.metrics).map(([unit, metrics]) => (
          <ComparisonChart key={unit} unit={unit} metrics={metrics} />
        ))}
        {report.cashflow_items.length > 0 && (
          <CashFlowChart
            items={report.cashflow_items}
            unit={report.metrics.find((m) => / (thousands|millions|billions)$/.test(m.unit))?.unit}
          />
        )}
      </div>

      {report.metrics.length > 0 && <Figures report={report} />}

      <section aria-labelledby="risks-h">
        <h3 id="risks-h">Risk assessment</h3>
        {report.is_demo && (
          <p className="muted">
            Severity on sample reports is our own judgment, not a rating from the filing.
          </p>
        )}
        {risks.length === 0 ? (
          <p>No risks were extracted from this report.</p>
        ) : (
          <ul className="risks" aria-label="Risks">
            {risks.map((risk, i) => (
              <li key={i} className={`panel ${risk.severity}`}>
                <span className={`badge ${risk.severity}`}>
                  <span aria-hidden="true">{ICON[risk.severity]} </span>
                  {humanize(risk.severity)}
                </span>
                <h4>{humanize(risk.category)}</h4>
                <p>{risk.summary}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </article>
  );
}

export default function ReportView({ id }: { id: number }) {
  const load = useCallback(() => getReport(id), [id]);
  const { data, error, retry } = useLoad(load);
  const missing = error instanceof ApiError && error.status === 404;

  return (
    <>
      <p>
        <a href="#/">Back to all reports</a>
      </p>
      {error ? (
        <div role="alert" className="notice">
          <p>
            {missing
              ? "This report isn't available. Uploads can only be opened in the browser that made them."
              : "The report couldn't be loaded."}
          </p>
          {!missing && (
            <button className="button" onClick={retry}>
              Try again
            </button>
          )}
        </div>
      ) : data ? (
        <Report report={data} />
      ) : (
        <p role="status">Loading report…</p>
      )}
    </>
  );
}
