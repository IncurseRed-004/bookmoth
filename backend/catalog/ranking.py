"""Result deduplication, metadata enrichment, and relevance ranking."""

from __future__ import annotations

import re
from rapidfuzz import fuzz

from catalog.providers.base import NormalizedResult

# Higher weight = higher trust/quality source when merging duplicates or breaking ties.
SOURCE_TRUST_ORDER: dict[str, float] = {
    "Standard Ebooks": 10.0,
    "Project Gutenberg": 9.0,
    "OpenStax": 8.8,
    "Internet Archive": 7.5,
    "MIT OpenCourseWare": 7.2,
    "Open Textbook Library": 7.4,
    "Wikimedia Commons": 7.3,
    "DOAB / Open Access Books": 7.0,
    "OpenAlex OA": 6.8,
    "Crossref": 6.4,
    "arXiv": 6.8,
    "PubMed Central": 6.5,
    "Wikisource": 6.2,
    "DOAJ": 6.0,
    "MANGA Plus": 6.0,
    "WEBTOON": 6.0,
    "Tapas": 5.8,
    "Tappytoon": 5.8,
    "VIZ": 5.8,
    "Comic Book Plus": 6.0,
    "Digital Comic Museum": 5.5,
    "Open Library": 5.0,
    "Khan Academy": 4.8,
}

PREFERRED_FORMATS = ("epub", "pdf", "cbz", "azw3", "kepub", "mobi", "txt", "html")


def _normalize_text(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (value or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _primary_author(authors: list[str]) -> str:
    if not authors:
        return ""
    # Handle "Austen, Jane" vs "Jane Austen" cleanly by sorting tokens.
    tokens = sorted(_normalize_text(authors[0]).split())
    return " ".join(tokens)


def _score_result(query: str, item: NormalizedResult) -> float:
    norm_query = _normalize_text(query)
    norm_title = _normalize_text(item.title)

    # 1. Title fuzzy match (0..50 points) + whole-word query match bonus (0..6 points)
    if norm_query and norm_title:
        full_sim = fuzz.token_sort_ratio(norm_query, norm_title)
        partial_sim = fuzz.partial_ratio(norm_query, norm_title)
        title_sim = (0.7 * full_sim) + (0.3 * partial_sim)
    else:
        title_sim = 0.0
    score = (title_sim / 100.0) * 50.0

    query_words = norm_query.split()
    title_words = set(norm_title.split())
    if query_words and all(w in title_words for w in query_words):
        score += 6.0

    # 2. Author match bonus (0..15 points)
    if item.authors and norm_query:
        best_author = max(fuzz.token_set_ratio(norm_query, _normalize_text(a)) for a in item.authors)
        if best_author >= 60:
            score += (best_author / 100.0) * 15.0

    # 3. Direct download availability (+20 points)
    if item.download_available:
        score += 20.0
    elif item.access == "borrow_only":
        score -= 5.0

    # 4. Format preference (+8 points for EPUB/PDF)
    fmt_types = {f.get("type", "").lower() for f in item.formats}
    if "epub" in fmt_types or "pdf" in fmt_types:
        score += 8.0
    elif fmt_types:
        score += 3.0

    # 5. License clarity (+5 points)
    lic = item.license_label.lower()
    if any(k in lic for k in ("public domain", "cc ", "creative commons", "open access")):
        score += 5.0

    # 6. Source trust order (0..10 points)
    score += SOURCE_TRUST_ORDER.get(item.source_name, 3.0)

    # 7. Cover + description completeness (+2 each)
    if item.cover_url:
        score += 2.0
    if item.description:
        score += 2.0

    return round(score, 2)


def _merge_pair(primary: NormalizedResult, secondary: NormalizedResult) -> NormalizedResult:
    """Merge metadata and non-conflicting formats from secondary into primary."""
    if not primary.cover_url and secondary.cover_url:
        primary.cover_url = secondary.cover_url
    if not primary.description and secondary.description:
        primary.description = secondary.description
    if not primary.year and secondary.year:
        primary.year = secondary.year
    if not primary.authors and secondary.authors:
        primary.authors = secondary.authors

    existing_types = {f.get("type") for f in primary.formats}
    for fmt in secondary.formats:
        if fmt.get("type") and fmt["type"] not in existing_types:
            primary.formats.append(fmt)
            existing_types.add(fmt["type"])

    if secondary.id not in primary.alternate_ids:
        primary.alternate_ids.append(secondary.id)

    # Keep formats ordered cleanly
    primary.formats.sort(
        key=lambda f: PREFERRED_FORMATS.index(f["type"]) if f.get("type") in PREFERRED_FORMATS else 99
    )
    return primary


def _is_duplicate(a: NormalizedResult, b: NormalizedResult) -> bool:
    if a.type != b.type:
        return False
    title_a = _normalize_text(a.title)
    title_b = _normalize_text(b.title)
    if not title_a or not title_b:
        return False

    title_ratio = fuzz.token_sort_ratio(title_a, title_b)
    if title_ratio < 88:
        return False

    auth_a = _primary_author(a.authors)
    auth_b = _primary_author(b.authors)
    if auth_a and auth_b:
        return fuzz.token_sort_ratio(auth_a, auth_b) >= 75
    return title_ratio >= 95


def rank_and_deduplicate(query: str, results: list[NormalizedResult]) -> list[NormalizedResult]:
    """Score, deduplicate (keeping best source + enriched metadata), and sort results."""
    if not results:
        return []

    # Score every item first so higher-quality sources win deduplication.
    for item in results:
        item.relevance_score = _score_result(query, item)

    results.sort(key=lambda r: r.relevance_score, reverse=True)

    deduped: list[NormalizedResult] = []
    for candidate in results:
        merged = False
        for existing in deduped:
            if _is_duplicate(existing, candidate):
                _merge_pair(existing, candidate)
                existing.relevance_score = _score_result(query, existing)
                merged = True
                break
        if not merged:
            deduped.append(candidate)

    deduped.sort(key=lambda r: r.relevance_score, reverse=True)
    for idx, item in enumerate(deduped):
        item.is_best_match = idx == 0
        if idx == 0:
            item.badge = item.badge or "Best match"

    return deduped
