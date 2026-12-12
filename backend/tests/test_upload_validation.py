import pytest

from app import pdf
from conftest import make_pdf, upload


@pytest.mark.parametrize(
    ("data", "content_type", "detail"),
    [
        (b"hello", "text/plain", "Only PDF files are allowed."),
        (b"not a pdf", "application/pdf", "Only PDF files are allowed."),
        (b"", "application/pdf", "Only PDF files are allowed."),
        (b"%PDF-1.7 truncated garbage", "application/pdf", "The PDF could not be read."),
    ],
    ids=["wrong-type", "spoofed-type", "empty", "corrupt"],
)
def test_rejects_files_that_are_not_readable_pdfs(client, fake_gemini, data, content_type, detail):
    response = upload(client, data, content_type=content_type)

    assert response.status_code == 400
    assert response.json() == {"detail": detail}
    assert fake_gemini.calls == []


def test_rejects_encrypted_pdf(client, fake_gemini):
    response = upload(client, make_pdf(password="secret"))

    assert response.status_code == 400
    assert response.json() == {"detail": "Encrypted PDFs are not supported."}
    assert fake_gemini.calls == []


def test_rejects_file_over_the_size_limit(client, fake_gemini, monkeypatch):
    data = make_pdf()
    monkeypatch.setattr(pdf, "MAX_FILE_SIZE", len(data) - 1)

    response = upload(client, data)

    assert response.status_code == 413
    assert fake_gemini.calls == []


def test_rejects_pdf_over_the_page_limit(client, fake_gemini, monkeypatch):
    monkeypatch.setattr(pdf, "MAX_PAGES", 2)

    response = upload(client, make_pdf(pages=3))

    assert response.status_code == 400
    assert response.json() == {"detail": "The PDF has too many pages."}
    assert fake_gemini.calls == []


def test_rejects_overlong_query(client, fake_gemini):
    response = upload(client, make_pdf(), query="x" * 2001)

    assert response.status_code == 422
    assert fake_gemini.calls == []
