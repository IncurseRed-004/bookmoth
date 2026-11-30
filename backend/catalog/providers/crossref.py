"""Crossref academic books, monographs, and DOI works provider."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class CrossrefProvider(BaseProvider):
    """Official Crossref API indexing scholarly books, chapters, and journal papers."""

    slug = "crossref"
    name = "Crossref"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()
    supported_types = ("book", "textbook", "paper")

    API_URL = "https://api.crossref.org/works"

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        clean = query.strip()
        if not clean:
            return []

        req_type = ((filters or {}).get("type") or "").strip().lower()
        params: dict[str, Any] = {
            "query": clean,
            "rows": 12,
            "mailto": getattr(settings, "BOOKMOTH_CONTACT_EMAIL", "legal@bookmoth.example"),
        }
        if req_type in ("book", "textbook"):
            params["filter"] = "type:book"

        with self.make_client(timeout=6.0) as client:
            resp = client.get(self.API_URL, params=params)
            resp.raise_for_status()
            items = (resp.json().get("message") or {}).get("items") or []

        results: list[NormalizedResult] = []
        for raw in items:
            doi = raw.get("DOI")
            titles = raw.get("title") or []
            if not doi or not titles:
                continue

            title = str(titles[0]).strip()
            authors = [
                f"{a.get('given', '')} {a.get('family', '')}".strip()
                for a in (raw.get("author") or [])[:5]
                if a.get("family") or a.get("given")
            ]
            date_parts = ((raw.get("published") or {}).get("date-parts") or [[]])[0]
            year = date_parts[0] if date_parts and isinstance(date_parts[0], int) else None

            cr_type = (raw.get("type") or "").lower()
            item_type = (
                "textbook"
                if req_type == "textbook"
                else ("book" if "book" in cr_type or "monograph" in cr_type else "paper")
            )

            pdf_link = None
            for link in raw.get("link") or []:
                if (link.get("content-type") or "").lower() == "application/pdf" and link.get("URL"):
                    pdf_link = link["URL"]
                    break

            licenses = raw.get("license") or []
            license_url = licenses[0].get("URL", "") if licenses else ""
            license_label = "Creative Commons / OA" if "creativecommons.org" in license_url else "Publisher / DOI Metadata"
            publisher = raw.get("publisher") or "Crossref"

            item = NormalizedResult(
                id=f"{self.slug}:{doi}",
                title=title,
                authors=authors,
                year=year,
                language="en",
                type=item_type,  # type: ignore[arg-type]
                cover_url=None,
                description=f"Published by {publisher} · DOI: {doi}",
                source_name=self.name,
                license_label=license_label,
                attribution=f"{publisher} via Crossref",
                formats=[{"type": "pdf", "size": None}] if pdf_link else [],
                download_available=False,
                access="read_online",
                read_url=pdf_link or f"https://doi.org/{doi}",
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
