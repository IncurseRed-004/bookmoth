"""Open Library provider for metadata/cover enrichment and public scan links."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class OpenLibraryProvider(BaseProvider):
    """
    Open Library search provider.

    Used primarily for metadata/cover enrichment, autocomplete suggestions, and
    linking to open/public-scan editions or borrow-only records without offering
    unauthorized direct downloads.
    """

    slug = "openlibrary"
    name = "Open Library"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()
    supported_types = ("book",)

    SEARCH_URL = "https://openlibrary.org/search.json"

    def _normalize_doc(self, doc: dict[str, Any]) -> NormalizedResult | None:
        key = doc.get("key") or ""
        ext_id = key.replace("/works/", "").strip("/")
        if not ext_id:
            return None

        title = (doc.get("title") or "Untitled").strip()
        authors = [a.strip() for a in (doc.get("author_name") or []) if a]
        year = doc.get("first_publish_year")
        langs = doc.get("language") or ["eng"]
        lang_code = "en" if "eng" in langs else langs[0][:2].lower()

        cover_i = doc.get("cover_i")
        cover_url = f"https://covers.openlibrary.org/b/id/{cover_i}-M.jpg" if cover_i else None

        ebook_access = doc.get("ebook_access", "no_ebook")
        public_scan = bool(doc.get("public_scan_b"))
        ia_ids = doc.get("ia") or []

        if public_scan or ebook_access == "public":
            access = "read_online"
            license_label = "Public Domain / Open Scan"
        elif ebook_access == "borrowable":
            access = "borrow_only"
            license_label = "Borrow only (Open Library)"
        else:
            access = "read_online"
            license_label = "Metadata / Library Catalog"

        read_url = f"https://openlibrary.org{key}" if key.startswith("/") else f"https://openlibrary.org/works/{ext_id}"

        subjects = doc.get("subject") or []
        description = f"Subjects: {', '.join(subjects[:5])}" if subjects else None

        return NormalizedResult(
            id=f"{self.slug}:{ext_id}",
            title=title,
            authors=authors,
            year=year if isinstance(year, int) else None,
            language=lang_code,
            type="book",
            cover_url=cover_url,
            description=description,
            source_name=self.name,
            license_label=license_label,
            attribution=f"Open Library ({ext_id})",
            formats=[],
            download_available=False,
            access=access,
            read_url=read_url,
            alternate_ids=[f"internet_archive:{ia}" for ia in ia_ids[:2] if public_scan],
        )

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        fields = "key,title,author_name,first_publish_year,language,cover_i,ebook_access,public_scan_b,ia,subject"
        url = f"{self.SEARCH_URL}?q={quote_plus(query.strip())}&limit=12&fields={fields}"

        with self.make_client() as client:
            resp = client.get(url)
            resp.raise_for_status()
            payload = resp.json()

        results: list[NormalizedResult] = []
        for doc in payload.get("docs") or []:
            normalized = self._normalize_doc(doc)
            if normalized:
                cache.set(f"provider_item:{normalized.id}", normalized, timeout=self.cache_ttl_seconds)
                results.append(normalized)
        return results

    def get_item(self, external_id: str) -> NormalizedResult | None:
        cache_key = f"provider_item:{self.slug}:{external_id}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        with self.make_client() as client:
            resp = client.get(f"https://openlibrary.org/works/{quote_plus(external_id)}.json")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            work = resp.json()

        raw_desc = work.get("description")
        description = raw_desc.get("value") if isinstance(raw_desc, dict) else raw_desc
        covers = work.get("covers") or []
        cover_url = f"https://covers.openlibrary.org/b/id/{covers[0]}-M.jpg" if covers else None

        item = NormalizedResult(
            id=f"{self.slug}:{external_id}",
            title=work.get("title") or "Untitled",
            authors=[],
            description=description if isinstance(description, str) else None,
            cover_url=cover_url,
            source_name=self.name,
            license_label="Open Library Catalog",
            attribution=f"Open Library ({external_id})",
            download_available=False,
            access="read_online",
            read_url=f"https://openlibrary.org/works/{external_id}",
        )
        cache.set(cache_key, item, timeout=self.cache_ttl_seconds)
        return item

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        # Open Library records link online / enrich metadata; direct downloads come from
        # Gutendex or verified public-domain Internet Archive items.
        return None
