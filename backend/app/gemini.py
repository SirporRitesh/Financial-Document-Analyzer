"""The only module that talks to Gemini."""
import os

from google import genai
from google.genai import types

DEFAULT_MODEL = "gemini-3.6-flash"
TIMEOUT_MS = 60_000


def get_model() -> str:
    return os.getenv("GEMINI_MODEL") or DEFAULT_MODEL


def create_client(api_key: str) -> genai.Client:
    """The SDK sends the key in the x-goog-api-key header, never in the URL."""
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def analyze(api_key: str, model: str, pdf: bytes, query: str) -> str:
    with create_client(api_key) as client:
        response = client.models.generate_content(
            model=model,
            contents=[types.Part.from_bytes(data=pdf, mime_type="application/pdf"), query],
        )
    if not response.text:
        raise ValueError("empty response")
    return response.text
