"""arXiv open-access research papers provider with polite 1 req / 3s throttling."""

from __future__ import annotations

import re
import threading
import time
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote_plus

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}

# Global lock + timestamp so arXiv API respects the required <= 1 request per 3 seconds.
_arxiv_lock = threading.Lock()
_last_arxiv_request_ts = 0.0
ARXIV_MIN_INTERVAL_SECONDS = 3.0


def _respect_arxiv_rate_limit() -> None:
    global _last_arxiv_request_ts
    with _arxiv_lock:
        now = time.monotonic()
        elapsed = now - _last_arxiv_request_ts
        if _last_arxiv_request_ts > 0 and elapsed < ARXIV_MIN_INTERVAL_SECONDS:
            time.sleep(ARXIV_MIN_INTERVAL_SECONDS - elapsed)
        _last_arxiv_request_ts = time.monotonic()


def _extract_arxiv_id(abs_url: str) -> str:
    match = re.search(r"arxiv\.org/abs/(.+?)(?:v\d+)?$", abs_url.strip())
    return match.group(1) if match else abs_url.rstrip("/").split("/")[-1]


class ArxivProvider(BaseProvider):
    """Open-access preprints and research papers from arXiv.org."""

    slug = "arxiv"
    name = "arXiv"
    cache_ttl_seconds = 24 * 3600  # Cache aggressively per arXiv guidelines
    allowed_download_domains = ("arxiv.org", "*.arxiv.org")
    supported_types = ("paper",)

    API_URL = "https://export.arxiv.org/api/query"

    def _parse_feed(self, xml_text: str) -> list[NormalizedResult]:
        root = ET.fromstring(xml_text)
        results: list[NormalizedResult] = []

        for entry in root.findall("atom:entry", ATOM_NS):
            id_el = entry.find("atom:id", ATOM_NS)
            title_el = entry.find("atom:title", ATOM_NS)
            summary_el = entry.find("atom:summary", ATOM_NS)
            published_el = entry.find("atom:published", ATOM_NS)

            if id_el is None or not id_el.text:
                continue

            abs_url = id_el.text.strip()
            arxiv_id = _extract_arxiv_id(abs_url)
            title = re.sub(r"\s+", " ", (title_el.text or "Untitled")).strip() if title_el is not None else "Untitled"
            description = (
                re.sub(r"\s+", " ", (summary_el.text or "")).strip()[:500]
                if summary_el is not None and summary_el.text
                else None
            )

            authors = []
            for author_el in entry.findall("atom:author", ATOM_NS):
                name_el = author_el.find("atom:name", ATOM_NS)
                if name_el is not None and name_el.text:
                    authors.append(name_el.text.strip())

            year = None
            if published_el is not None and published_el.text and len(published_el.text) >= 4:
                if published_el.text[:4].isdigit():
                    year = int(published_el.text[:4])

            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"
            item = NormalizedResult(
                id=f"{self.slug}:{arxiv_id}",
                title=title,
                authors=authors,
                year=year,
                language="en",
                type="paper",
                cover_url=None,
                description=description,
                source_name=self.name,
                license_label="arXiv Open Access",
                attribution=f"arXiv:{arxiv_id}",
                formats=[{"type": "pdf", "size": None, "url": pdf_url}],
                download_available=True,
                access="direct",
                read_url=abs_url,
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def _build_search_query(self, query: str) -> str:
        clean = query.strip()
        tokens = re.findall(r"[a-zA-Z0-9]+", clean)
        if not tokens:
            return f"all:{clean}"
        if len(tokens) == 1:
            return f"all:{tokens[0]}"
        # Use AND across meaningful tokens (skipping tiny stopwords) and let httpx URL-encode spaces.
        stopwords = {"a", "an", "and", "in", "is", "of", "on", "or", "the", "to", "for"}
        meaningful = [t for t in tokens if t.lower() not in stopwords] or tokens
        return " AND ".join(f"all:{t}" for t in meaningful[:6])

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        search_expr = self._build_search_query(query)
        _respect_arxiv_rate_limit()
        with self.make_client(timeout=5.0) as client:
            resp = client.get(
                self.API_URL,
                params={"search_query": search_expr, "max_results": 10},
            )
            resp.raise_for_status()
            return self._parse_feed(resp.text)

    def get_item(self, external_id: str) -> NormalizedResult | None:
        cache_key = f"provider_item:{self.slug}:{external_id}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        _respect_arxiv_rate_limit()
        with self.make_client(timeout=5.0) as client:
            resp = client.get(f"{self.API_URL}?id_list={quote_plus(external_id)}")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            parsed = self._parse_feed(resp.text)
            return parsed[0] if parsed else None

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        if fmt and fmt.lower().strip() != "pdf":
            return None
        safe_id = external_id.replace("/", "_")
        return DownloadResolution(
            url=f"https://arxiv.org/pdf/{external_id}",
            filename=f"arxiv_{safe_id}.pdf",
            mimetype="application/pdf",
            expected_size=None,
        )
