"""Checks an upload is a small, readable PDF before it goes anywhere."""
import io

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_PAGES = 100
_CHUNK = 64 * 1024


def read_pdf(upload: UploadFile) -> bytes:
    """Return the file's bytes, or raise an HTTPException. Nothing is kept on disk."""
    not_a_pdf = HTTPException(400, "Only PDF files are allowed.")
    if upload.content_type != "application/pdf":
        raise not_a_pdf

    data = bytearray()
    while chunk := upload.file.read(_CHUNK):
        data += chunk
        if len(data) > MAX_FILE_SIZE:
            raise HTTPException(413, "File too large. Maximum allowed size is 10MB.")
    if not data.startswith(b"%PDF-"):
        raise not_a_pdf

    try:
        reader = PdfReader(io.BytesIO(data))
        encrypted = reader.is_encrypted
        pages = 0 if encrypted else len(reader.pages)
    except Exception:
        raise HTTPException(400, "The PDF could not be read.") from None

    if encrypted:
        raise HTTPException(400, "Encrypted PDFs are not supported.")
    if not pages:
        raise HTTPException(400, "The PDF could not be read.")
    if pages > MAX_PAGES:
        raise HTTPException(400, "The PDF has too many pages.")
    return bytes(data)
