"""Open-access academic books provider (DOAB / OpenAlex OA Books)."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class DoabOpenBooksProvider(BaseProvider):
    """
    Open-access academic books and monographs.

    Note: DOAB's legacy REST endpoint (`/rest/search`) restricts public IPs (HTTP 403),
    so we query OpenAlex's open-access book index (`type:book,is_oa:true`) with our
    polite contact email and surface verified open-access PDFs cleanly.
    """

    slug = "doab"
    name = "DOAB / OpenAlex Books"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()  # External OA publishers vary; direct link only if OA PDF verified
    supported_types = ("book", "textbook", "paper")

    OPENALEX_URL = "https://api.openalex.org/works"

    def _normalize_work(self, work: dict[str, Any], req_type: str = "") -> NormalizedResult:
        oa_id = (work.get("id") or "").split("/")[-1]
        title = (work.get("title") or "Untitled").strip()
        authors = [
            (a.get("author") or {}).get("display_name", "").strip()
            for a in (work.get("authorships") or [])
            if (a.get("author") or {}).get("display_name")
        ][:5]
        year = work.get("publication_year")
        lang = (work.get("language") or "en")[:2].lower()

        best_oa = work.get("best_oa_location") or {}
        pdf_url = best_oa.get("pdf_url")
        landing_url = best_oa.get("landing_page_url") or work.get("doi") or work.get("id")
        license_raw = best_oa.get("license") or "Open Access"
        license_label = license_raw.upper() if license_raw.startswith("cc-") else str(license_raw)

        has_pdf = bool(pdf_url and str(pdf_url).startswith("https://"))
        formats = [{"type": "pdf", "size": None, "url": pdf_url}] if has_pdf else []
        work_type = (work.get("type") or "").lower()
        item_type = (
            "paper"
            if req_type == "paper" or work_type == "article"
            else ("textbook" if req_type == "textbook" else "book")
        )

        return NormalizedResult(
            id=f"{self.slug}:{oa_id}",
            title=title,
            authors=authors,
            year=year if isinstance(year, int) else None,
            language=lang or "en",
            type=item_type,  # type: ignore[arg-type]
            cover_url=None,
            description=None,
            source_name="DOAB / Open Access Books" if item_type != "paper" else "OpenAlex OA",
            license_label=license_label,
            attribution=f"OpenAlex OA ({oa_id})",
            formats=formats,
            download_available=False,
            access="read_online",
            read_url=pdf_url or landing_url,
        )

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        req_type = ((filters or {}).get("type") or "").strip().lower()
        oa_filter = "is_oa:true" if req_type == "paper" else "is_oa:true,type:book"
        params = {
            "search": query.strip(),
            "filter": oa_filter,
            "per-page": 15,
            "mailto": getattr(settings, "BOOKMOTH_CONTACT_EMAIL", "legal@bookmoth.example"),
        }
        with self.make_client(timeout=6.0) as client:
            resp = client.get(self.OPENALEX_URL, params=params)
            if resp.status_code != 200:
                return []
            works = resp.json().get("results") or []

        results: list[NormalizedResult] = []
        for w in works:
            item = self._normalize_work(w, req_type=req_type)
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)
        return results

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
