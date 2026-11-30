"""Wikimedia Commons provider for public-domain and CC-licensed PDF books."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class WikimediaCommonsProvider(BaseProvider):
    """Searches 470,000+ public-domain & open-licensed PDFs hosted on Wikimedia Commons."""

    slug = "wikimedia_commons"
    name = "Wikimedia Commons"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ("upload.wikimedia.org", "commons.wikimedia.org")
    supported_types = ("book", "comic", "textbook")

    API_URL = "https://commons.wikimedia.org/w/api.php"

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        clean = query.strip()
        if not clean:
            return []

        with self.make_client(timeout=6.0) as client:
            resp = client.get(
                self.API_URL,
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"{clean} filetype:pdf",
                    "gsrnamespace": 6,
                    "gsrlimit": 12,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime",
                    "format": "json",
                },
            )
            resp.raise_for_status()
            pages = ((resp.json().get("query") or {}).get("pages") or {})

        req_type = (filters or {}).get("type")
        item_type = req_type if req_type in ("book", "comic", "textbook") else "book"

        results: list[NormalizedResult] = []
        for page_id, page in pages.items():
            raw_title = (page.get("title") or "").replace("File:", "", 1)
            clean_title = re.sub(r"\.pdf$", "", raw_title, flags=re.IGNORECASE).replace("_", " ").strip()
            ii = (page.get("imageinfo") or [{}])[0]
            pdf_url = ii.get("url")
            mime = ii.get("mime", "")
            size_val = ii.get("size")
            if not pdf_url or "pdf" not in mime.lower():
                continue

            # Strip tracking query params from Commons imageinfo URL
            direct_url = pdf_url.split("?")[0]
            item = NormalizedResult(
                id=f"{self.slug}:{page_id}",
                title=clean_title or f"Commons PDF #{page_id}",
                authors=["Wikimedia Commons"],
                year=None,
                language="en",
                type=item_type,  # type: ignore[arg-type]
                cover_url=None,
                description="Public-domain or Creative Commons PDF hosted on Wikimedia Commons.",
                source_name=self.name,
                license_label="Public Domain / Creative Commons",
                attribution=f"Wikimedia Commons (File:{raw_title})",
                formats=[{"type": "pdf", "size": size_val, "url": direct_url}],
                download_available=True,
                access="direct",
                read_url=f"https://commons.wikimedia.org/wiki/File:{quote(raw_title.replace(' ', '_'))}",
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def get_item(self, external_id: str) -> NormalizedResult | None:
        return cache.get(f"provider_item:{self.slug}:{external_id}")

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        if fmt and fmt.lower().strip() != "pdf":
            return None
        item = self.get_item(external_id)
        if not item or not item.formats:
            return None
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", item.title).strip("_")[:80] or "document"
        return DownloadResolution(
            url=item.formats[0]["url"],
            filename=f"{safe_name}.pdf",
            mimetype="application/pdf",
            expected_size=item.formats[0].get("size"),
        )
