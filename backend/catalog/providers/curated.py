"""Local curated catalog provider (OpenStax, MIT OCW, Open Textbook Library, Khan Academy, Comics)."""

from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz

from catalog.models import CuratedResource
from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class CuratedProvider(BaseProvider):
    """Searches the local `CuratedResource` table with fuzzy matching."""

    slug = "curated"
    name = "Curated Open Library"
    cache_ttl_seconds = 3600
    allowed_download_domains = ("assets.openstax.org", "openstax.org", "*.openstax.org")
    supported_types = ("book", "comic", "textbook", "paper")

    def _to_normalized(self, row: CuratedResource) -> NormalizedResult:
        has_pdf = bool(row.pdf_url) and row.access == "direct"
        formats = [{"type": "pdf", "size": None, "url": row.pdf_url}] if has_pdf else []

        return NormalizedResult(
            id=f"{self.slug}:{row.slug_id}",
            title=row.title,
            authors=list(row.authors or []),
            year=row.year,
            language=row.language or "en",
            type=row.type,  # type: ignore[arg-type]
            cover_url=row.cover_url or None,
            description=row.description or None,
            source_name=row.source_name,
            license_label=row.license_label,
            attribution=row.attribution or row.source_name,
            formats=formats,
            download_available=has_pdf,
            access=row.access,  # type: ignore[arg-type]
            read_url=row.read_url or None,
            badge=row.badge or None,
        )

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        clean = query.strip().lower()
        if not clean:
            return []

        qs = CuratedResource.objects.filter(is_active=True)
        req_type = (filters or {}).get("type")
        if req_type and req_type != "all":
            qs = qs.filter(type=req_type)

        matched: list[tuple[float, CuratedResource]] = []
        tokens = [t for t in re.findall(r"[a-z0-9]+", clean) if len(t) > 1]

        for row in qs:
            haystack = f"{row.title} {row.subject} {' '.join(row.authors or [])} {row.description}".lower()
            title_score = fuzz.WRatio(clean, row.title.lower())
            subject_score = fuzz.token_set_ratio(clean, f"{row.title} {row.subject}".lower())
            token_hits = sum(1 for tok in tokens if tok in haystack)

            if title_score >= 62 or subject_score >= 70 or (tokens and token_hits == len(tokens)):
                matched.append((max(title_score, subject_score) + token_hits * 5, row))

        matched.sort(key=lambda pair: pair[0], reverse=True)
        return [self._to_normalized(row) for _, row in matched[:12]]

    def get_item(self, external_id: str) -> NormalizedResult | None:
        row = CuratedResource.objects.filter(slug_id=external_id, is_active=True).first()
        return self._to_normalized(row) if row else None

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        row = CuratedResource.objects.filter(slug_id=external_id, is_active=True).first()
        if not row or row.access != "direct" or not row.pdf_url:
            return None
        if fmt and fmt.lower().strip() != "pdf":
            return None

        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", row.title).strip("_")[:80] or "textbook"
        return DownloadResolution(
            url=row.pdf_url,
            filename=f"{safe_name}.pdf",
            mimetype="application/pdf",
            expected_size=None,
        )
