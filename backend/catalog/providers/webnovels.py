"""Web novels outbound-only provider (Royal Road, Wattpad, Wuxiaworld, Webnovel)."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult

WEB_NOVEL_PLATFORMS = [
    ("royalroad", "Royal Road", "https://www.royalroad.com/fictions/search?title={q}", "https://www.royalroad.com/fictions/best-rated"),
    ("wattpad", "Wattpad", "https://www.wattpad.com/search/{q}", "https://www.wattpad.com/stories"),
    ("wuxiaworld", "Wuxiaworld", "https://www.wuxiaworld.com/search?query={q}", "https://www.wuxiaworld.com/novels"),
    ("webnovel", "Webnovel", "https://www.webnovel.com/search?keywords={q}", "https://www.webnovel.com/ranking/novel/all_time/power_rank"),
]


class WebNovelLinksProvider(BaseProvider):
    """
    Strictly outbound link-out provider for web novel platforms.

    Never scrapes or downloads from Royal Road, Wattpad, Wuxiaworld, or Webnovel.
    """

    slug = "webnovels"
    name = "Web Novels (Read Online)"
    cache_ttl_seconds = 3600
    allowed_download_domains = ()
    supported_types = ("webnovel",)

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        clean = query.strip()
        req_type = (filters or {}).get("type", "").strip().lower()
        # Only surface platform link cards when browsing web novels (or explicit type=webnovel)
        # so normal book searches aren't diluted by generic outbound search links.
        if req_type != "webnovel":
            return []

        encoded = quote_plus(clean) if clean else "browse"
        results: list[NormalizedResult] = []
        for slug, platform_name, url_tpl, browse_url in WEB_NOVEL_PLATFORMS:
            title = f"Search “{clean}” on {platform_name}" if clean else f"Browse {platform_name}"
            read_url = url_tpl.format(q=encoded) if clean else browse_url
            results.append(
                NormalizedResult(
                    id=f"{self.slug}:{slug}:{encoded[:40]}",
                    title=title,
                    authors=[platform_name],
                    year=None,
                    language="en",
                    type="webnovel",
                    cover_url=None,
                    description="Downloads depend on author permission / platform features.",
                    source_name=platform_name,
                    license_label="Platform / Author Terms",
                    attribution=f"Read online at {platform_name}",
                    formats=[],
                    download_available=False,
                    access="read_online",
                    read_url=read_url,
                )
            )
        return results

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
