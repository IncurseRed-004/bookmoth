"""DOAJ (Directory of Open Access Journals) research articles provider."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class DoajProvider(BaseProvider):
    """Open-access journal articles indexed by DOAJ API v3."""

    slug = "doaj"
    name = "DOAJ"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()  # Publisher PDF hosts vary; direct links open safely in read_url
    supported_types = ("paper",)

    API_URL = "https://doaj.org/api/v3/search/articles/"

    def _normalize_article(self, rec: dict[str, Any]) -> NormalizedResult | None:
        ext_id = rec.get("id")
        bib = rec.get("bibjson") or {}
        if not ext_id or not bib.get("title"):
            return None

        title = str(bib["title"]).strip()
        authors = [a.get("name", "").strip() for a in (bib.get("author") or []) if a.get("name")][:6]
        year_raw = bib.get("year")
        year = int(year_raw) if str(year_raw).isdigit() else None

        links = bib.get("link") or []
        fulltext_url = None
        for link in links:
            if link.get("type") == "fulltext" and link.get("url"):
                fulltext_url = link["url"]
                break

        journal = (bib.get("journal") or {}).get("title") or "DOAJ"
        licenses = (bib.get("journal") or {}).get("license") or []
        license_label = licenses[0].get("type", "Open Access") if licenses and isinstance(licenses[0], dict) else "Open Access (DOAJ)"

        return NormalizedResult(
            id=f"{self.slug}:{ext_id}",
            title=title,
            authors=authors,
            year=year,
            language="en",
            type="paper",
            cover_url=None,
            description=(bib.get("abstract") or f"Published in {journal}")[:400],
            source_name=self.name,
            license_label=license_label,
            attribution=f"{journal} via DOAJ",
            formats=[{"type": "pdf", "size": None}] if (fulltext_url and fulltext_url.lower().endswith(".pdf")) else [],
            download_available=False,
            access="read_online",
            read_url=fulltext_url or f"https://doaj.org/article/{ext_id}",
        )

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        url = f"{self.API_URL}{quote(query.strip())}?pageSize=8"
        with self.make_client(timeout=5.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            rows = resp.json().get("results") or []

        results: list[NormalizedResult] = []
        for rec in rows:
            item = self._normalize_article(rec)
            if item:
                cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
                results.append(item)
        return results

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
