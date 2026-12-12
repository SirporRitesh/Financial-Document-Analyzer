import { listReports, type ReportSummary } from "./api";
import { formatValue } from "./format";
import { useLoad } from "./useLoad";
import YoyBadge from "./YoyBadge";

function Row({ report }: { report: ReportSummary }) {
  const { headline, risk_counts: risks } = report;
  return (
    <li>
      <a className="row" href={`#/reports/${report.id}`}>
        <span className="row-name">
          <span className="company">{report.company_name}</span>
          <span className="muted">
            {report.ticker && <span>{report.ticker}</span>}
            <span>{report.fiscal_period}</span>
          </span>
        </span>
        <span className="row-figure">
          {headline && (
            <>
              <span className="muted">{headline.name}</span>
              <strong>{formatValue(headline.value, headline.unit)}</strong>
              <YoyBadge change={headline.yoy_change_pct} />
            </>
          )}
        </span>
        <span className="row-tags">
          {risks.high > 0 && (
            <span className="badge high">
              {risks.high} high {risks.high === 1 ? "risk" : "risks"}
            </span>
          )}
          <span className="badge">{report.is_demo ? "Sample 10-K" : "Your upload"}</span>
        </span>
      </a>
    </li>
  );
}

export default function Library() {
  const { data, error, retry } = useLoad(listReports);

  return (
    <>
      <h2>Report library</h2>
      <p className="lede">
        Annual-report figures, cash flow and risks in one place. Open a sample 10-K, or upload a
        report of your own.
      </p>
      {error ? (
        <div role="alert" className="notice">
          <p>The reports couldn't be loaded.</p>
          <button className="button" onClick={retry}>
            Try again
          </button>
        </div>
      ) : !data ? (
        <p role="status">Loading reports…</p>
      ) : data.length === 0 ? (
        <p className="notice">No reports yet. Upload one to get started.</p>
      ) : (
        <ul className="ledger">
          {data.map((report) => (
            <Row key={report.id} report={report} />
          ))}
        </ul>
      )}
    </>
  );
}
