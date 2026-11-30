"""Legal English-translated Manga (JP) & Manhwa (KR) provider via AniList + official publishers."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus, urlparse

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult

# Strictly allow-listed official licensed English manga/manhwa platforms (never scanlation/piracy sites).
OFFICIAL_ENGLISH_SITES = {
    "manga plus": "MANGA Plus",
    "viz": "VIZ",
    "shonen jump": "Shonen Jump",
    "webtoons": "WEBTOON",
    "webtoon": "WEBTOON",
    "tapas": "Tapas",
    "tappytoon": "Tappytoon",
    "kodansha": "Kodansha",
    "k manga": "K Manga",
    "azuki": "Azuki",
    "mangaplaza": "MangaPlaza",
    "comikey": "Comikey",
    "j-novel club": "J-Novel Club",
    "bookwalker": "BOOK☆WALKER",
    "yen press": "Yen Press",
    "seven seas": "Seven Seas",
}

OFFICIAL_ENGLISH_DOMAINS = (
    "mangaplus.shueisha.co.jp",
    "www.viz.com",
    "viz.com",
    "www.webtoons.com",
    "webtoons.com",
    "tapas.io",
    "www.tappytoon.com",
    "tappytoon.com",
    "kodansha.us",
    "kmanga.kodansha.com",
    "www.azuki.co",
    "azuki.co",
    "mangaplaza.com",
    "comikey.com",
    "j-novel.club",
    "global.bookwalker.jp",
    "yenpress.com",
    "sevenseasentertainment.com",
)

ANILIST_QUERY = """
query ($search: String, $country: CountryCode, $sort: [MediaSort], $perPage: Int) {
  Page(perPage: $perPage) {
    media(search: $search, type: MANGA, countryOfOrigin: $country, sort: $sort, isAdult: false) {
      id
      siteUrl
      countryOfOrigin
      title { english romaji }
      startDate { year }
      coverImage { large }
      description(asHtml: false)
      staff(perPage: 2) { nodes { name { full } } }
      externalLinks { site url language }
    }
  }
}
"""


def _clean_html(text: str | None) -> str | None:
    if not text:
        return None
    stripped = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", stripped).strip()[:360]


def _pick_official_english_link(
    media: dict[str, Any], title: str, country: str
) -> tuple[str, str]:
    """Return (read_url, publisher_label) preferring official licensed English platforms."""
    for link in media.get("externalLinks") or []:
        url = link.get("url") or ""
        site = (link.get("site") or "").strip()
        host = (urlparse(url).hostname or "").lower()
        site_key = site.lower()
        if any(dom == host or host.endswith(f".{dom}") for dom in OFFICIAL_ENGLISH_DOMAINS) or (
            site_key in OFFICIAL_ENGLISH_SITES
        ):
            return url, OFFICIAL_ENGLISH_SITES.get(site_key, site or "Official Publisher")

    encoded = quote_plus(title)
    if country == "KR":
        return f"https://www.webtoons.com/en/search?keyword={encoded}", "WEBTOON (Search)"
    return f"https://mangaplus.shueisha.co.jp/search_result?keyword={encoded}", "MANGA Plus (Search)"


class MangaManhwaProvider(BaseProvider):
    """
    Aggregates English-translated Manga (Japan) and Manhwa (Korea) using the
    public AniList GraphQL metadata API and links strictly to official English
    publishers (MANGA Plus, WEBTOON, Tapas, Tappytoon, VIZ, etc.).
    """

    slug = "manga_manhwa"
    name = "Official Manga & Manhwa"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ()
    supported_types = ("manga", "manhwa", "comic")

    GRAPHQL_URL = "https://graphql.anilist.co"

    def _query_anilist(
        self, search: str | None, country: str, per_page: int = 10
    ) -> list[NormalizedResult]:
        variables: dict[str, Any] = {
            "country": country,
            "perPage": per_page,
            "sort": ["SEARCH_MATCH"] if search else ["POPULARITY_DESC"],
        }
        if search:
            variables["search"] = search

        with self.make_client(timeout=6.0) as client:
            resp = client.post(
                self.GRAPHQL_URL,
                json={"query": ANILIST_QUERY, "variables": variables},
            )
            resp.raise_for_status()
            media_list = ((resp.json().get("data") or {}).get("Page") or {}).get("media") or []

        item_type = "manhwa" if country == "KR" else "manga"
        results: list[NormalizedResult] = []
        for m in media_list:
            titles = m.get("title") or {}
            en_title = (titles.get("english") or "").strip()
            romaji = (titles.get("romaji") or "").strip()
            display_title = en_title or romaji
            if not display_title:
                continue

            authors = [
                (node.get("name") or {}).get("full", "").strip()
                for node in ((m.get("staff") or {}).get("nodes") or [])
                if (node.get("name") or {}).get("full")
            ]
            read_url, publisher = _pick_official_english_link(m, display_title, country)
            year = (m.get("startDate") or {}).get("year")
            desc = _clean_html(m.get("description"))
            if romaji and en_title and romaji.lower() != en_title.lower():
                desc = f"Original title: {romaji}. {desc or ''}".strip()

            item = NormalizedResult(
                id=f"{self.slug}:{m['id']}",
                title=display_title,
                authors=authors,
                year=year if isinstance(year, int) else None,
                language="en",
                type=item_type,  # type: ignore[arg-type]
                cover_url=(m.get("coverImage") or {}).get("large"),
                description=desc,
                source_name=publisher,
                license_label="Official English Release (Read Online)",
                attribution=f"{publisher} · Metadata via AniList",
                formats=[],
                download_available=False,
                access="read_online",
                read_url=read_url,
                badge="English Translated",
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        clean = query.strip()
        req_type = ((filters or {}).get("type") or "").strip().lower()

        if req_type == "manga":
            return self._query_anilist(clean or None, "JP", per_page=15)
        if req_type == "manhwa":
            return self._query_anilist(clean or None, "KR", per_page=15)

        if not clean:
            return []

        # For general ("all") or "comic" searches, fetch top 5 JP manga + top 5 KR manhwa.
        manga_hits = self._query_anilist(clean, "JP", per_page=5)
        manhwa_hits = self._query_anilist(clean, "KR", per_page=5)
        return manga_hits + manhwa_hits

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        return None
