"""OpenAlex REST API client."""

from __future__ import annotations

import os
from typing import Any

import httpx

BASE_URL = "https://api.openalex.org"
TIMEOUT = 30.0
MAX_AUTHORS = 8


class OpenAlexError(Exception):
    """Raised when the OpenAlex API returns an error response."""


def _build_headers() -> dict[str, str]:
    """Build request headers, injecting a Bearer key from the env when present."""
    headers = {"Accept": "application/json"}
    api_key = os.environ.get("OPENALEX_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _build_params(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build query params, adding mailto for the polite pool when configured."""
    params: dict[str, Any] = {}
    mailto = os.environ.get("OPENALEX_MAILTO")
    if mailto:
        params["mailto"] = mailto
    if extra:
        params.update({k: v for k, v in extra.items() if v is not None})
    return params


def _get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Perform a GET request against the OpenAlex API and return parsed JSON."""
    url = f"{BASE_URL}{path}"
    try:
        response = httpx.get(
            url,
            headers=_build_headers(),
            params=_build_params(params),
            timeout=TIMEOUT,
            follow_redirects=True,
        )
    except httpx.RequestError as exc:
        raise OpenAlexError(f"Request to OpenAlex failed: {exc}") from exc

    if response.status_code >= 400:
        message = _extract_error_message(response)
        raise OpenAlexError(
            f"OpenAlex returned HTTP {response.status_code}: {message}"
        )

    try:
        return response.json()
    except ValueError as exc:
        raise OpenAlexError("OpenAlex returned a non-JSON response") from exc


def _extract_error_message(response: httpx.Response) -> str:
    """Pull a human-readable error message out of an error response."""
    try:
        body = response.json()
    except ValueError:
        return response.text[:300] or response.reason_phrase
    if isinstance(body, dict):
        return str(body.get("message") or body.get("error") or body)
    return str(body)


def _authors(work: dict[str, Any]) -> list[str]:
    """Extract up to MAX_AUTHORS author display names from a work."""
    authorships = work.get("authorships") or []
    names = []
    for authorship in authorships[:MAX_AUTHORS]:
        author = authorship.get("author") or {}
        name = author.get("display_name")
        if name:
            names.append(name)
    return names


def _primary_topic(work: dict[str, Any]) -> str | None:
    """Extract the primary topic display name from a work."""
    topic = work.get("primary_topic") or {}
    return topic.get("display_name")


def _pdf_url(work: dict[str, Any]) -> str | None:
    """Extract the best open-access PDF URL from a work."""
    best = work.get("best_oa_location") or {}
    return best.get("pdf_url")


def _oa_info(work: dict[str, Any]) -> tuple[str | None, bool]:
    """Extract the open-access status and is_oa flag from a work."""
    oa = work.get("open_access") or {}
    return oa.get("oa_status"), bool(oa.get("is_oa"))


def _trim_work(work: dict[str, Any]) -> dict[str, Any]:
    """Reduce a full OpenAlex work object to the fields we expose."""
    oa_status, is_oa = _oa_info(work)
    return {
        "id": work.get("id"),
        "doi": work.get("doi"),
        "title": work.get("title") or work.get("display_name"),
        "publication_year": work.get("publication_year"),
        "authors": _authors(work),
        "primary_topic": _primary_topic(work),
        "oa_status": oa_status,
        "is_oa": is_oa,
        "cited_by_count": work.get("cited_by_count"),
        "pdf_url": _pdf_url(work),
        "landing_page_url": (work.get("primary_location") or {}).get(
            "landing_page_url"
        ),
    }


def _reconstruct_abstract(work: dict[str, Any]) -> str | None:
    """Rebuild plain-text abstract from OpenAlex's inverted index."""
    index = work.get("abstract_inverted_index")
    if not index:
        return None
    positions: list[tuple[int, str]] = []
    for word, locations in index.items():
        for location in locations:
            positions.append((location, word))
    if not positions:
        return None
    positions.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positions)


def search_works(
    query: str,
    filters: str | None = None,
    per_page: int = 10,
    sort: str | None = None,
) -> list[dict[str, Any]]:
    """Search /works and return a list of trimmed work dicts."""
    if not query or not query.strip():
        raise OpenAlexError("Search query must not be empty")
    params: dict[str, Any] = {
        "search": query,
        "per-page": max(1, min(per_page, 200)),
    }
    if filters:
        params["filter"] = filters
    if sort:
        params["sort"] = sort
    data = _get("/works", params)
    results = data.get("results") or []
    return [_trim_work(work) for work in results]


def _normalize_id(raw_id: str) -> str:
    """Map a raw OpenAlex id, OpenAlex URL, or DOI to a /works path."""
    value = raw_id.strip()
    if not value:
        raise OpenAlexError("Work id must not be empty")

    lowered = value.lower()

    # Full OpenAlex URL, e.g. https://openalex.org/W123
    if "openalex.org/" in lowered:
        work_id = value.rstrip("/").rsplit("/", 1)[-1]
        return f"/works/{work_id}"

    # DOI URL, e.g. https://doi.org/10.1/abc
    if "doi.org/" in lowered:
        doi = value.split("doi.org/", 1)[1]
        return f"/works/doi:{doi}"

    # Bare DOI, e.g. 10.1234/abc.def
    if value.startswith("10.") and "/" in value:
        return f"/works/doi:{value}"

    # Raw OpenAlex id, e.g. W123
    return f"/works/{value}"


def get_work(work_id: str) -> dict[str, Any]:
    """Fetch a single work by OpenAlex id, DOI, or URL; include the abstract."""
    path = _normalize_id(work_id)
    work = _get(path)
    trimmed = _trim_work(work)
    trimmed["abstract"] = _reconstruct_abstract(work)
    return trimmed
