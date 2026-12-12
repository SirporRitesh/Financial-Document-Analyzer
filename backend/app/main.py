import logging
import os
import time
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from app import gemini
from app.pdf import read_pdf

MAX_QUERY_LENGTH = 2000
DEFAULT_QUERY = (
    "Analyze this financial document for investment insights. "
    "Return your answer as plain text only, without any formatting, bullet points, or markdown."
)

# Logs go to stdout only. Never log keys, URLs, filenames, queries, document
# contents or exception messages: any of them can carry user data or secrets.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
for _name in ("httpx", "httpx2", "httpcore", "httpcore2", "google_genai"):
    logging.getLogger(_name).setLevel(logging.WARNING)
# pypdf's warnings quote bytes from the uploaded file.
logging.getLogger("pypdf").setLevel(logging.CRITICAL)
logger = logging.getLogger("app")

app = FastAPI(title="Financial Document Analyzer")


@app.get("/")
def root():
    return {"message": "Financial Document Analyzer API is running"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/analyze")
def analyze_document(
    file: UploadFile = File(...),
    query: str = Form(DEFAULT_QUERY, max_length=MAX_QUERY_LENGTH),
):
    """Analyze an uploaded PDF. A sync handler, so a slow model call does not block others."""
    started = time.perf_counter()
    request_id = str(uuid.uuid4())
    pdf = read_pdf(file)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.error("analysis unavailable: GEMINI_API_KEY is not set")
        raise HTTPException(503, "Analysis is not configured.")

    model = gemini.get_model()
    try:
        analysis = gemini.analyze(api_key, model, pdf, query)
    except Exception as error:
        logger.error(
            "analysis failed id=%s error=%s status=%s",
            request_id, type(error).__name__, getattr(error, "code", None),
        )
        raise HTTPException(502, "The analysis service failed. Please try again.") from None

    seconds = time.perf_counter() - started
    logger.info("analysis done id=%s bytes=%d seconds=%.2f", request_id, len(pdf), seconds)
    return {
        "status": "success",
        "query": query,
        "analysis": analysis,
        "model": model,
        "file_processed": file.filename,
        "file_id": request_id,
        "processing_time": f"{seconds:.2f}s",
    }
