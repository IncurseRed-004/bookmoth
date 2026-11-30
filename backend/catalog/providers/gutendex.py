"""Project Gutenberg provider backed by the Gutendex JSON API."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult

# Priority order when picking a default downloadable format from Gutendex.
FORMAT_PREFERENCE = [
    ("epub", "application/epub+zip"),
    ("mobi", "application/x-mobipocket-ebook"),
    ("txt", "text/plain"),
    ("html", "text/html"),
]

MIME_BY_TYPE = {
    "epub": "application/epub+zip",
    "mobi": "application/x-mobipocket-ebook",
    "txt": "text/plain; charset=utf-8",
    "html": "text/html; charset=utf-8",
}


def _slugify_filename(title: str, ext: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", title).strip("_")[:80] or "book"
    return f"{safe}.{ext}"


class GutendexProvider(BaseProvider):
    """Priority provider for public-domain books from Project Gutenberg."""

    slug = "gutendex"
    name = "Project Gutenberg"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ("www.gutenberg.org", "gutenberg.org", "*.gutenberg.org")
    supported_types = ("book",)

    BASE_URL = "https://gutendex.com/books/"

    def _extract_formats(self, raw_formats: dict[str, str]) -> list[dict[str, Any]]:
        extracted: list[dict[str, Any]] = []
        seen_types: set[str] = set()

        for fmt_type, mime_prefix in FORMAT_PREFERENCE:
            for mime_key, url in raw_formats.items():
                if not url or fmt_type in seen_types:
                    continue
                if mime_key.startswith(mime_prefix):
                    # Avoid zip wrappers for html/txt when direct file exists unless needed
                    if url.endswith(".zip") and fmt_type in ("html", "txt"):
                        continue
                    extracted.append({"type": fmt_type, "size": None, "url": url})
                    seen_types.add(fmt_type)
                    break

        return extracted

    def _normalize_item(self, item: dict[str, Any]) -> NormalizedResult:
        ext_id = str(item.get("id", ""))
        title = (item.get("title") or "Untitled").strip()
        authors = [a.get("name", "").strip() for a in item.get("authors", []) if a.get("name")]
        languages = item.get("languages") or ["en"]
        raw_formats = item.get("formats") or {}
        formats = self._extract_formats(raw_formats)
        cover_url = raw_formats.get("image/jpeg")

        copyright_flag = item.get("copyright")
        if copyright_flag is False:
            license_label = "Public Domain"
        elif copyright_flag is True:
            license_label = "Copyrighted – verify terms"
        else:
            license_label = "Public Domain (US)"

        subjects = item.get("subjects") or []
        description = "; ".join(subjects[:4]) if subjects else None
        is_direct = bool(formats) and copyright_flag is not True

        return NormalizedResult(
            id=f"{self.slug}:{ext_id}",
            title=title,
            authors=authors,
            year=None,
            language=languages[0] if languages else "en",
            type="book",
            cover_url=cover_url,
            description=description,
            source_name=self.name,
            license_label=license_label,
            attribution=f"Project Gutenberg (ID #{ext_id}) via Gutendex",
            formats=formats,
            download_available=is_direct,
            access="direct" if is_direct else "read_online",
            read_url=f"https://www.gutenberg.org/ebooks/{ext_id}",
        )

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        url = f"{self.BASE_URL}?search={quote_plus(query.strip())}"
        lang = (filters or {}).get("lang")
        if lang:
            url += f"&languages={quote_plus(lang)}"

        with self.make_client(timeout=7.5) as client:
            resp = client.get(url)
            if resp.status_code >= 500:
                resp = client.get(url)
            resp.raise_for_status()
            payload = resp.json()

        results = []
        for raw in (payload.get("results") or [])[:25]:
            normalized = self._normalize_item(raw)
            cache.set(f"provider_item:{normalized.id}", normalized, timeout=self.cache_ttl_seconds)
            results.append(normalized)
        return results

    def get_item(self, external_id: str) -> NormalizedResult | None:
        cache_key = f"provider_item:{self.slug}:{external_id}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        with self.make_client() as client:
            resp = client.get(f"{self.BASE_URL}{quote_plus(external_id)}/")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            item = self._normalize_item(resp.json())
            cache.set(cache_key, item, timeout=self.cache_ttl_seconds)
            return item

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        item = self.get_item(external_id)
        if not item or not item.download_available or not item.formats:
            return None

        chosen = None
        if fmt:
            requested = fmt.lower().strip()
            chosen = next((f for f in item.formats if f["type"] == requested), None)
        if not chosen:
            chosen = item.formats[0]

        fmt_type = chosen["type"]
        return DownloadResolution(
            url=chosen["url"],
            filename=_slugify_filename(item.title, fmt_type),
            mimetype=MIME_BY_TYPE.get(fmt_type, "application/octet-stream"),
            expected_size=chosen.get("size"),
        )
