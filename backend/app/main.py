import logging
import os
import time
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app import access, db, export, gemini, seed
from app.pdf import MAX_FILE_SIZE, read_pdf
from app.web import Guard

MAX_QUERY_LENGTH = 2000
# The file plus the multipart framing and the query field.
MAX_BODY_SIZE = MAX_FILE_SIZE + 64 * 1024
# The built web app (`npm run build`), served from the same origin as the API.
FRONTEND_DIST = Path(
    os.getenv("FRONTEND_DIST") or Path(__file__).resolve().parents[2] / "frontend" / "dist"
)

# Logs go to stdout only. Never log keys, URLs, filenames, queries, document
# contents or exception messages: any of them can carry user data or secrets.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
for _name in ("httpx", "httpx2", "httpcore", "httpcore2", "google_genai"):
    logging.getLogger(_name).setLevel(logging.WARNING)
# pypdf's warnings quote bytes from the uploaded file.
logging.getLogger("pypdf").setLevel(logging.CRITICAL)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        db.upgrade()
        seed.seed()
    except Exception as error:
        # A database error message can contain the connection URL.
        logger.error("database setup failed error=%s", type(error).__name__)
        raise RuntimeError("database setup failed; check DATABASE_URL") from None
    yield


app = FastAPI(title="Financial Document Analyzer", lifespan=lifespan)
app.add_middleware(Guard, max_body_size=lambda: MAX_BODY_SIZE)


def _summary(report: db.Report) -> dict:
    fields = ("id", "company_name", "ticker", "fiscal_period", "is_demo", "source_url",
              "created_at")
    summary = {name: getattr(report, name) for name in fields}
    # Revenue if the report has it, otherwise whatever came first.
    metric = next(
        (m for m in report.metrics if m.name.lower() == "revenue"),
        report.metrics[0] if report.metrics else None,
    )
    summary["headline"] = metric and {
        name: getattr(metric, name) for name in ("name", "value", "unit", "yoy_change_pct")
    }
    severities = Counter(risk.severity for risk in report.risks)
    summary["risk_counts"] = {level: severities[level] for level in ("high", "medium", "low")}
    return summary


def _detail(report: db.Report) -> dict:
    def rows(items, *names):
        return [{name: getattr(item, name) for name in names} for item in items]

    return _summary(report) | {
        "executive_summary": report.executive_summary,
        "model": report.model,
        "metrics": rows(report.metrics, "name", "category", "value", "unit",
                        "yoy_change_pct", "source_page"),
        "risks": rows(report.risks, "category", "severity", "summary"),
        "cashflow_items": rows(report.cashflow_items, "label", "amount", "direction"),
    }


def _visible_to(request: Request):
    """Demo reports are public; an upload is visible only with its owner's token."""
    token = access.read_token(request)
    if not token:
        return db.Report.is_demo
    return or_(db.Report.is_demo, db.Report.owner_hash == access.digest(token))


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/reports")
def list_reports(
    request: Request,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    query = (
        select(db.Report).where(_visible_to(request))
        .order_by(db.Report.id.desc()).limit(limit).offset(offset)
        .options(selectinload(db.Report.metrics), selectinload(db.Report.risks))
    )
    with db.session() as s:
        return {"items": [_summary(report) for report in s.scalars(query)]}


@app.get("/api/reports/{report_id}")
def get_report(report_id: int, request: Request):
    query = select(db.Report).where(db.Report.id == report_id, _visible_to(request))
    with db.session() as s:
        report = s.scalar(query)
        if not report:
            raise HTTPException(404, "Report not found.")
        return _detail(report)


@app.get("/api/export/metrics.csv")
def export_metrics():
    return Response(
        export.metrics_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="metrics.csv"'},
    )


@app.post("/api/analyze", status_code=201)
def analyze_document(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    query: str = Form("", max_length=MAX_QUERY_LENGTH),
):
    """Analyze an uploaded PDF. A sync handler, so a slow model call does not block others."""
    started = time.perf_counter()
    request_id = str(uuid.uuid4())
    pdf = read_pdf(file)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("analysis unavailable: GEMINI_API_KEY is not set")
        raise HTTPException(503, "Analysis is not configured.")

    token = access.read_token(request) or access.new_token()
    access.reserve_analysis(token, access.client_ip(request))

    model = gemini.get_model()
    failed_model = model

    def log_failure(name: str, attempt: int, error: Exception) -> None:
        nonlocal failed_model
        failed_model = name
        logger.error(
            "analysis failed id=%s model=%s attempt=%d error=%s status=%s reason=%s",
            request_id, name, attempt, type(error).__name__,
            getattr(error, "code", None), getattr(error, "status", None),
        )

    try:
        data, model = gemini.analyze(api_key, model, pdf, query, log_failure)
    except Exception as error:
        code = getattr(error, "code", None)
        if gemini.is_overloaded(error):
            raise HTTPException(
                503,
                f"Upstream Gemini API ({failed_model}) is temporarily unavailable due to high "
                "demand (503). Please retry shortly or browse the pre-seeded reports.",
            ) from None
        if code == 429:
            raise HTTPException(
                503, "The analysis service is over quota. Please try again later."
            ) from None
        if code in (401, 403, 404):  # our key or model name, not the reader's document
            raise HTTPException(503, "Analysis is not configured correctly.") from None
        raise HTTPException(502, "The analysis service failed. Please try again.") from None

    with db.session() as s:
        report = db.new_report(data, owner_hash=access.digest(token), model=model)
        s.add(report)
        s.commit()
        body = _detail(report)

    response.headers[access.HEADER] = token
    response.set_cookie(
        access.COOKIE, token, max_age=60 * 60 * 24 * 365, httponly=True, samesite="lax",
        secure=request.url.scheme == "https",
    )
    logger.info(
        "analysis done id=%s model=%s bytes=%d seconds=%.2f",
        request_id, model, len(pdf), time.perf_counter() - started,
    )
    return body


if (FRONTEND_DIST / "index.html").is_file():
    # Checked only after every route above (and /docs). The app uses hash routes, so
    # there is no fallback page: unknown paths, /api ones included, stay 404.
    app.frontend("/", directory=FRONTEND_DIST, fallback=None)
else:

    @app.get("/")
    def root():
        return {"message": "Financial Document Analyzer API is running"}
