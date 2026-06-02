"""Open-access full-text fetching and extraction."""

from __future__ import annotations

import os
import tempfile

import httpx
from pypdf import PdfReader
from pypdf.errors import PdfReadError

TIMEOUT = 60.0
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


def _looks_like_pdf(response: httpx.Response, data: bytes) -> bool:
    """Decide whether a downloaded response is actually a PDF."""
    content_type = response.headers.get("content-type", "").lower()
    if "application/pdf" in content_type:
        return True
    return data[:5].startswith(b"%PDF")


def _download(pdf_url: str) -> tuple[bytes | None, str | None]:
    """Download a URL with a browser User-Agent. Returns (data, error)."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"}
    try:
        response = httpx.get(
            pdf_url,
            headers=headers,
            timeout=TIMEOUT,
            follow_redirects=True,
        )
    except httpx.RequestError as exc:
        return None, f"Failed to download PDF: {exc}"

    if response.status_code >= 400:
        return None, (
            f"Failed to download PDF: HTTP {response.status_code} "
            f"from {pdf_url}"
        )

    data = response.content
    if not _looks_like_pdf(response, data):
        content_type = response.headers.get("content-type", "unknown")
        return None, (
            f"Downloaded content does not appear to be a PDF "
            f"(content-type: {content_type})"
        )
    return data, None


def _extract_text(path: str) -> tuple[str, int]:
    """Extract text from a PDF file path. Returns (text, page_count)."""
    reader = PdfReader(path)
    pages = reader.pages
    chunks = []
    for page in pages:
        text = page.extract_text() or ""
        if text:
            chunks.append(text)
    return "\n\n".join(chunks), len(pages)


def fetch_fulltext(pdf_url: str, max_chars: int = 20000) -> str:
    """Download an open-access PDF and return extracted text (truncated).

    Returns a clear error string instead of raising on failure.
    """
    if not pdf_url:
        return "Error: no PDF URL provided."

    data, error = _download(pdf_url)
    if error:
        return f"Error: {error}"

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=".pdf", delete=False
        ) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            text, page_count = _extract_text(tmp_path)
        except (PdfReadError, ValueError) as exc:
            return f"Error: failed to parse PDF: {exc}"
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not text.strip():
        return (
            f"Error: PDF downloaded ({page_count} pages) but no extractable "
            "text was found (it may be a scanned/image-only document)."
        )

    header = f"[Full text extracted from {page_count} page(s)]\n\n"
    if len(text) > max_chars:
        truncated = text[:max_chars]
        note = (
            f"\n\n[Truncated: showing {max_chars} of {len(text)} characters "
            f"from {page_count} pages.]"
        )
        return header + truncated + note
    return header + text
