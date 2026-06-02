"""MCP server exposing OpenAlex search and open-access full-text tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from . import client
from .client import OpenAlexError
from .pdf import fetch_fulltext

mcp = FastMCP("openalex")


@mcp.tool()
def search_works(
    query: str,
    filters: str | None = None,
    per_page: int = 10,
    sort: str | None = None,
) -> list[dict[str, Any]]:
    """Search scholarly works in OpenAlex.

    Args:
        query: Free-text search across titles, abstracts, and fulltext.
        filters: Raw OpenAlex filter string (comma-separated key:value pairs).
            Examples:
              "is_oa:true,from_publication_date:2020-01-01"
              "cited_by_count:>100,type:article"
        per_page: Number of results to return (1-200).
        sort: Optional OpenAlex sort, e.g. "cited_by_count:desc" or
            "publication_date:desc".

    Returns:
        A list of trimmed work records (id, doi, title, year, authors,
        primary_topic, oa_status, is_oa, cited_by_count, pdf_url,
        landing_page_url).
    """
    return client.search_works(
        query=query, filters=filters, per_page=per_page, sort=sort
    )


@mcp.tool()
def get_work(id: str) -> dict[str, Any]:
    """Fetch full metadata and a reconstructed abstract for one work.

    Args:
        id: An OpenAlex ID ("W2741809807"), a DOI ("10.1234/abc" or
            "https://doi.org/10.1234/abc"), or an OpenAlex URL
            ("https://openalex.org/W2741809807").

    Returns:
        The trimmed work record plus an "abstract" field (reconstructed from
        OpenAlex's inverted index; may be null if unavailable).
    """
    return client.get_work(id)


@mcp.tool()
def fetch_pdf(id: str, max_chars: int = 20000) -> str:
    """Fetch and extract the open-access full text for a work.

    Looks up the work, and if an open-access PDF is available, downloads it
    and returns the extracted text (truncated to max_chars). If the work is
    paywalled with no OA PDF, returns the abstract and landing page URL
    instead so the user can decide how to proceed.

    Args:
        id: An OpenAlex ID, DOI, or URL (same forms as get_work).
        max_chars: Maximum characters of full text to return.

    Returns:
        Extracted full text, or a clear message when no OA PDF is available.
    """
    try:
        work = client.get_work(id)
    except OpenAlexError as exc:
        return f"Error: could not look up work: {exc}"

    pdf_url = work.get("pdf_url")
    if pdf_url:
        return fetch_fulltext(pdf_url, max_chars=max_chars)

    title = work.get("title") or "(untitled)"
    abstract = work.get("abstract") or "(no abstract available)"
    landing = work.get("landing_page_url") or work.get("doi") or "(no URL)"
    return (
        "This work is not open access — no downloadable full-text PDF is "
        "available via OpenAlex.\n\n"
        f"Title: {title}\n"
        f"OA status: {work.get('oa_status')}\n\n"
        f"Abstract:\n{abstract}\n\n"
        f"Landing page: {landing}"
    )


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
