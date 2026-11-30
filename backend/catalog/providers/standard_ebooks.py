"""Standard Ebooks provider using polite public catalog search & downloads."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import html as html_lib
import re
from typing import Any
from urllib.parse import quote_plus

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult

MIME_BY_FMT = {
    "epub": "application/epub+zip",
    "azw3": "application/x-mobi8-ebook",
    "kepub": "application/epub+zip",
}


class StandardEbooksProvider(BaseProvider):
    """High-typography public-domain ebooks from Standard Ebooks."""

    slug = "standard_ebooks"
    name = "Standard Ebooks"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ("standardebooks.org", "www.standardebooks.org")
    supported_types = ("book",)

    BASE_URL = "https://standardebooks.org"

    def _parse_search_html(self, body: str) -> list[str]:
        # Extract unique /ebooks/<author>/<title> paths from catalog search HTML.
        paths: list[str] = []
        seen: set[str] = set()
        for match in re.finditer(r'href="(/ebooks/[a-z0-9-]+/[a-z0-9-]+(?:/[a-z0-9-]+)?)"', body):
            path = match.group(1)
            if path.endswith("/downloads") or "/tags/" in path or "/collections/" in path:
                continue
            if path not in seen:
                seen.add(path)
                paths.append(path)
            if len(paths) >= 8:
                break
        return paths

    def _parse_book_page(self, path: str, body: str) -> NormalizedResult | None:
        title_match = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.DOTALL)
        raw_title = re.sub(r"<[^>]+>", "", title_match.group(1)).strip() if title_match else ""
        title = html_lib.unescape(raw_title) if raw_title else path.split("/")[-1].replace("-", " ").title()

        author_match = re.search(r'<p[^>]*class="[^"]*author[^"]*"[^>]*>(.*?)</p>', body, re.DOTALL)
        authors: list[str] = []
        if author_match:
            raw_auth = re.sub(r"<[^>]+>", "", author_match.group(1)).strip()
            if raw_auth:
                authors = [html_lib.unescape(raw_auth)]

        if not authors:
            # Fallback from URL path /ebooks/<author>/<title>
            parts = path.strip("/").split("/")
            if len(parts) >= 2:
                authors = [parts[1].replace("-", " ").title()]

        cover_match = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', body)
        cover_url = cover_match.group(1) if cover_match else None

        desc_match = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]+)"', body)
        description = html_lib.unescape(desc_match.group(1)) if desc_match else None

        formats: list[dict[str, Any]] = []
        seen_fmts: set[str] = set()
        for dl_match in re.finditer(r'href="(/ebooks/[^"]+/downloads/[^"]+)"', body):
            dl_path = dl_match.group(1)
            if dl_path.endswith(".kepub.epub") and "kepub" not in seen_fmts:
                formats.append({"type": "kepub", "size": None, "url": f"{self.BASE_URL}{dl_path}"})
                seen_fmts.add("kepub")
            elif dl_path.endswith(".epub") and "_advanced" not in dl_path and "epub" not in seen_fmts:
                formats.append({"type": "epub", "size": None, "url": f"{self.BASE_URL}{dl_path}"})
                seen_fmts.add("epub")
            elif dl_path.endswith(".azw3") and "azw3" not in seen_fmts:
                formats.append({"type": "azw3", "size": None, "url": f"{self.BASE_URL}{dl_path}"})
                seen_fmts.add("azw3")

        ext_id = path.lstrip("/")
        return NormalizedResult(
            id=f"{self.slug}:{ext_id}",
            title=title,
            authors=authors,
            year=None,
            language="en",
            type="book",
            cover_url=cover_url,
            description=description,
            source_name=self.name,
            license_label="Public Domain (CC0 Typography)",
            attribution="Standard Ebooks",
            formats=formats,
            download_available=bool(formats),
            access="direct" if formats else "read_online",
            read_url=f"{self.BASE_URL}{path}",
        )

    def _fetch_book_by_path(self, path: str) -> NormalizedResult | None:
        item_cache_key = f"provider_item:{self.slug}:{path.lstrip('/')}"
        cached = cache.get(item_cache_key)
        if cached:
            return cached
        with self.make_client(timeout=6.0) as client:
            book_resp = client.get(f"{self.BASE_URL}{path}")
            if book_resp.status_code != 200:
                return None
            item = self._parse_book_page(path, book_resp.text)
            if item:
                cache.set(item_cache_key, item, timeout=self.cache_ttl_seconds)
            return item

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        with self.make_client(timeout=6.0) as client:
            resp = client.get(f"{self.BASE_URL}/ebooks", params={"query": query.strip()})
            if resp.status_code != 200:
                return []
            paths = self._parse_search_html(resp.text)[:8]

        if not paths:
            return []

        results: list[NormalizedResult] = []
        with ThreadPoolExecutor(max_workers=len(paths)) as pool:
            for item in pool.map(self._fetch_book_by_path, paths):
                if item:
                    results.append(item)
        return results

    def get_item(self, external_id: str) -> NormalizedResult | None:
        cache_key = f"provider_item:{self.slug}:{external_id}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        path = "/" + external_id.lstrip("/")
        with self.make_client(timeout=5.0) as client:
            resp = client.get(f"{self.BASE_URL}{path}")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            item = self._parse_book_page(path, resp.text)
            if item:
                cache.set(cache_key, item, timeout=self.cache_ttl_seconds)
            return item

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        item = self.get_item(external_id)
        if not item or not item.formats:
            return None

        requested = fmt.lower().strip() if fmt else None
        chosen = next((f for f in item.formats if f["type"] == requested), None) if requested else None
        if not chosen:
            chosen = next((f for f in item.formats if f["type"] == "epub"), item.formats[0])

        fmt_type = chosen["type"]
        ext = "kepub.epub" if fmt_type == "kepub" else fmt_type
        safe_title = re.sub(r"[^a-zA-Z0-9._-]+", "_", item.title).strip("_")[:80] or "ebook"
        dl_url = chosen["url"]
        if "?" not in dl_url:
            dl_url = f"{dl_url}?source=download"
        return DownloadResolution(
            url=dl_url,
            filename=f"{safe_title}.{ext}",
            mimetype=MIME_BY_FMT.get(fmt_type, "application/epub+zip"),
            expected_size=None,
        )
