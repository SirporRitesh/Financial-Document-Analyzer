import { useEffect, useRef, useState, type DragEvent } from "react";
import { analyze, checkPdf, uploadErrorMessage } from "./api";

export default function UploadDrawer(props: { onClose: () => void; onDone: (id: number) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const open = useRef(true);
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    open.current = true;
    if (!dialog.current?.open) dialog.current?.showModal();
    return () => {
      open.current = false;
    };
  }, []);

  async function choose(chosen: File | undefined) {
    if (!chosen || busy) return;
    const reason = await checkPdf(chosen);
    setFile(reason ? null : chosen);
    setProblem(reason ?? "");
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files[0]);
  }

  async function submit() {
    if (!file) return;
    setBusy(true);
    setProblem("");
    try {
      const report = await analyze(file);
      // If the drawer was closed meanwhile, don't pull the reader away from their page.
      if (open.current) props.onDone(report.id);
    } catch (error) {
      setProblem(uploadErrorMessage(error));
      setBusy(false);
    }
  }

  return (
    <dialog ref={dialog} className="drawer" aria-labelledby="upload-h" onClose={props.onClose}>
      <h2 id="upload-h">Upload a report</h2>
      <p className="disclosure">
        Your PDF is sent to Google Gemini for analysis, and on the free tier Google may use it to
        improve its products. Don't upload private or confidential documents. The file itself is
        never stored by this app; the extracted figures are saved and shown only to this browser.
      </p>

      <label
        className={dragging ? "dropzone dragging" : "dropzone"}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
      >
        <span>{file ? file.name : "Drop a PDF here, or choose one"}</span>
        <span className="muted">Up to 10 MB and 100 pages</span>
        <input
          type="file"
          accept="application/pdf,.pdf"
          aria-label="PDF file"
          disabled={busy}
          onChange={(e) => {
            choose(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </label>

      {problem && (
        <p role="alert" className="notice error">
          {problem}
        </p>
      )}
      {busy && <p role="status">Analyzing the report. This can take a minute or two.</p>}

      <div className="actions">
        <button className="button" onClick={() => dialog.current?.close()}>
          Close
        </button>
        <button className="button primary" onClick={submit} disabled={!file || busy}>
          Analyze report
        </button>
      </div>
    </dialog>
  );
}
