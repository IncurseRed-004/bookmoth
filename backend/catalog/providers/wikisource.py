"""Wikisource open-licensed & public-domain texts provider."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class WikisourceProvider(BaseProvider):
    """English Wikisource search for public-domain & CC BY-SA books and historical texts."""

    slug = "wikisource"
    name = "Wikisource"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()
    supported_types = ("book",)

    API_URL = "https://en.wikisource.org/w/api.php"

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        with self.make_client(timeout=6.0) as client:
            resp = client.get(
                self.API_URL,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": query.strip(),
                    "srnamespace": 0,
                    "srlimit": 10,
                    "format": "json",
                },
            )
            resp.raise_for_status()
            rows = ((resp.json().get("query") or {}).get("search") or [])

        results: list[NormalizedResult] = []
        for row in rows:
            page_id = row.get("pageid")
            title = (row.get("title") or "").strip()
            if not page_id or not title:
                continue
            snippet = re.sub(r"<[^>]+>", "", row.get("snippet") or "").strip()
            item = NormalizedResult(
                id=f"{self.slug}:{page_id}",
                title=title,
                authors=["Wikisource Contributors"],
                year=None,
                language="en",
                type="book",
                cover_url=None,
                description=snippet or None,
                source_name=self.name,
                license_label="Public Domain / CC BY-SA",
                attribution="English Wikisource",
                formats=[],
                download_available=False,
                access="read_online",
                read_url=f"https://en.wikisource.org/wiki/{quote(title.replace(' ', '_'))}",
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
