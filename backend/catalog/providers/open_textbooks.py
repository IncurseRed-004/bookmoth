"""Open Textbook Library official JSON catalog provider."""

from __future__ import annotations

from typing import Any

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class OpenTextbookLibraryProvider(BaseProvider):
    """Peer-reviewed open textbooks from the University of Minnesota Open Textbook Library."""

    slug = "open_textbook_library"
    name = "Open Textbook Library"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()  # Textbook hosts vary across university presses; link safely via read_url
    supported_types = ("textbook", "book")

    API_URL = "https://open.umn.edu/opentextbooks/textbooks.json"

    def _normalize(self, row: dict[str, Any]) -> NormalizedResult | None:
        ext_id = row.get("id")
        title = (row.get("title") or "").strip()
        if not ext_id or not title:
            return None

        authors = []
        for contrib in row.get("contributors") or []:
            full = f"{contrib.get('first_name', '')} {contrib.get('last_name', '')}".strip()
            if full:
                authors.append(full)

        year = row.get("copyright_year")
        lang_raw = (row.get("language") or "eng")[:2].lower()
        lang = "en" if lang_raw in ("en", "un") else lang_raw

        formats = []
        best_url = row.get("url")
        for fmt in row.get("formats") or []:
            ftype = (fmt.get("type") or "").lower()
            furl = fmt.get("url")
            if ftype == "pdf" and furl:
                formats.append({"type": "pdf", "size": None})
                best_url = furl
            elif ftype in ("ebook", "epub") and furl:
                formats.append({"type": "epub", "size": None})

        lic = row.get("license") or "Creative Commons"
        return NormalizedResult(
            id=f"{self.slug}:{ext_id}",
            title=title,
            authors=authors,
            year=year if isinstance(year, int) else None,
            language=lang,
            type="textbook",
            cover_url=None,
            description=(row.get("description") or "")[:360] or None,
            source_name=self.name,
            license_label=str(lic),
            attribution="Open Textbook Library (UMN)",
            formats=formats,
            download_available=False,
            access="read_online",
            read_url=best_url or row.get("url"),
        )

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        with self.make_client(timeout=6.0) as client:
            resp = client.get(self.API_URL, params={"q": query.strip()})
            resp.raise_for_status()
            rows = resp.json().get("data") or []

        results: list[NormalizedResult] = []
        for row in rows[:15]:
            item = self._normalize(row)
            if item:
                cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
                results.append(item)
        return results

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
