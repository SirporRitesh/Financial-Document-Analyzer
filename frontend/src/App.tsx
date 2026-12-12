import { lazy, Suspense, useEffect, useState } from "react";
import { CSV_URL } from "./api";
import Library from "./Library";
import UploadDrawer from "./UploadDrawer";

// Charts are most of the bundle, so they load with the first report opened.
const ReportView = lazy(() => import("./ReportView"));

// Hash routes need no server rewrite rules when FastAPI serves the built files.
const reportId = () => Number(/^#\/reports\/(\d+)$/.exec(window.location.hash)?.[1]) || null;

export default function App() {
  const [id, setId] = useState(reportId);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    const onChange = () => {
      setId(reportId());
      document.documentElement.scrollTop = 0;
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  return (
    <>
      <header className="topbar">
        <h1>
          <a href="#/">Financial Document Analyzer</a>
        </h1>
        <div className="actions">
          <a className="button" href={CSV_URL} download="metrics.csv" title="Sample reports only">
            Download metrics CSV
          </a>
          <button className="button primary" onClick={() => setUploading(true)}>
            Upload a report
          </button>
        </div>
      </header>
      <main>
        <Suspense fallback={<p role="status">Loading report…</p>}>
          {id ? <ReportView key={id} id={id} /> : <Library />}
        </Suspense>
      </main>
      {uploading && (
        <UploadDrawer
          onClose={() => setUploading(false)}
          onDone={(newId) => {
            setUploading(false);
            window.location.hash = `#/reports/${newId}`;
          }}
        />
      )}
    </>
  );
}
