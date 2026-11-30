"""Catalog search aggregation, parallel provider fan-out, caching, filtering, and autocorrect."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db.models import F
from rapidfuzz import fuzz

from catalog.models import CuratedResource, SearchLog
from catalog.providers import PROVIDER_REGISTRY
from catalog.providers.base import BaseProvider, NormalizedResult
from catalog.providers.curated import CuratedProvider
from catalog.ranking import rank_and_deduplicate
from catalog.suggestions import suggest_spell_correction

CATEGORY_BROWSE_QUERIES = {
    "book": "classic literature",
    "comic": "golden age comics",
    "paper": "machine learning",
}


def _make_cache_key(provider_slug: str, query: str, filters: dict[str, Any]) -> str:
    # Year filtering is applied post-aggregation, so exclude year keys from provider cache key.
    provider_filters = {k: v for k, v in filters.items() if k not in ("year_from", "year_to")}
    raw = json.dumps({"q": query.lower().strip(), "f": provider_filters}, sort_keys=True)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"provider_search:{provider_slug}:{digest}"


def _run_provider(provider: BaseProvider, query: str, filters: dict[str, Any]) -> tuple[str, str, list[NormalizedResult]]:
    cache_key = _make_cache_key(provider.slug, query, filters)
    cached = cache.get(cache_key)
    if cached is not None:
        return provider.slug, "ok", cached

    try:
        items = provider.search(query, filters)
        cache.set(cache_key, items, timeout=provider.cache_ttl_seconds)
        return provider.slug, "ok", items
    except Exception:
        return provider.slug, "error", []


def _matches_filters(item: NormalizedResult, filters: dict[str, Any]) -> bool:
    req_type = (filters.get("type") or "").strip().lower()
    if req_type and req_type != "all" and item.type != req_type:
        return False

    req_lang = (filters.get("lang") or "").strip().lower()
    if req_lang and item.language.lower() != req_lang:
        return False

    req_fmt = (filters.get("format") or "").strip().lower()
    if req_fmt:
        item_fmts = {f.get("type", "").lower() for f in item.formats}
        if req_fmt not in item_fmts:
            return False

    year_from = filters.get("year_from")
    year_to = filters.get("year_to")
    if year_from is not None:
        if item.year is None or item.year < year_from:
            return False
    if year_to is not None:
        if item.year is None or item.year > year_to:
            return False

    return True


def _apply_sort(results: list[NormalizedResult], sort_by: str) -> list[NormalizedResult]:
    if sort_by == "newest":
        return sorted(results, key=lambda r: (r.year or 0, r.relevance_score), reverse=True)
    if sort_by == "az":
        return sorted(results, key=lambda r: r.title.lower())
    return results


def _record_search_log(query: str) -> None:
    clean = query.strip()[:200]
    if len(clean) < 2:
        return
    try:
        updated = SearchLog.objects.filter(query__iexact=clean).update(
            search_count=F("search_count") + 1
        )
        if not updated:
            SearchLog.objects.create(query=clean, search_count=1)
    except Exception:
        pass


def _execute_parallel_search(
    query: str,
    filters: dict[str, Any],
) -> tuple[list[NormalizedResult], dict[str, str]]:
    req_type = (filters.get("type") or "").strip().lower()
    eligible_providers = [
        p
        for p in PROVIDER_REGISTRY.values()
        if not req_type or req_type == "all" or req_type in p.supported_types
    ]

    timeout_sec = getattr(settings, "BOOKMOTH_PROVIDER_TIMEOUT_SECONDS", 5.0)
    sources_status: dict[str, str] = {}
    raw_results: list[NormalizedResult] = []

    with ThreadPoolExecutor(max_workers=max(1, len(eligible_providers))) as executor:
        futures = {
            executor.submit(_run_provider, provider, query, filters): provider
            for provider in eligible_providers
        }
        for future, provider in futures.items():
            try:
                slug, status, items = future.result(timeout=timeout_sec)
                sources_status[slug] = status
                raw_results.extend(items)
            except FuturesTimeoutError:
                sources_status[provider.slug] = "timeout"
            except Exception:
                sources_status[provider.slug] = "error"

    ranked = rank_and_deduplicate(query, raw_results)
    for item in ranked:
        cache.set(f"provider_item:{item.id}", item, timeout=3600)
    return ranked, sources_status


def _results_are_weak(query: str, filtered: list[NormalizedResult]) -> bool:
    if not filtered:
        return True
    norm_q = query.lower().strip()
    top_sim = max(
        max(
            fuzz.token_sort_ratio(norm_q, r.title.lower()),
            fuzz.partial_ratio(norm_q, r.title.lower()) * 0.9,
        )
        for r in filtered[:3]
    )
    return top_sim < 62


def _browse_category(
    req_type: str,
    filters: dict[str, Any],
    sort_by: str,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    """Return curated + representative results when browsing a category without a search query."""
    if req_type == "webnovel":
        items = PROVIDER_REGISTRY["webnovels"].search("", {"type": "webnovel"})
        sources_status = {"webnovels": "ok"}
    elif req_type in ("manga", "manhwa"):
        items = PROVIDER_REGISTRY["manga_manhwa"].search("", {"type": req_type})
        sources_status = {"manga_manhwa": "ok"}
    elif req_type == "textbook":
        curated = CuratedProvider()
        rows = CuratedResource.objects.filter(type="textbook", is_active=True)
        items = [curated._to_normalized(r) for r in rows]
        sources_status = {"curated": "ok"}
    elif req_type == "comic":
        curated = CuratedProvider()
        rows = CuratedResource.objects.filter(type="comic", is_active=True)
        curated_items = [curated._to_normalized(r) for r in rows]
        ia_items, ia_status = _execute_parallel_search("golden age", {"type": "comic"})
        items = rank_and_deduplicate("comics", curated_items + ia_items)
        sources_status = {**ia_status, "curated": "ok"}
    else:
        fallback_q = CATEGORY_BROWSE_QUERIES.get(req_type, "science")
        items, sources_status = _execute_parallel_search(fallback_q, filters)

    filtered = [item for item in items if _matches_filters(item, filters)]
    sorted_results = _apply_sort(filtered, sort_by)
    total = len(sorted_results)
    start = max(0, (page - 1) * page_size)
    paginated = sorted_results[start : start + page_size]

    return {
        "query": "",
        "original_query": None,
        "corrected_query": None,
        "results": [item.to_public_dict() for item in paginated],
        "total": total,
        "page": page,
        "page_size": page_size,
        "sources_status": sources_status,
    }


def search_all_providers(
    query: str,
    filters: dict[str, Any] | None = None,
    sort_by: str = "best",
    page: int = 1,
    page_size: int = 30,
    allow_autocorrect: bool = True,
) -> dict[str, Any]:
    """Query matching providers in parallel, rank/deduplicate, autocorrect weak queries, and paginate."""
    clean_query = query.strip()
    active_filters = filters or {}
    req_type = (active_filters.get("type") or "").strip().lower()
    if not clean_query:
        if req_type and req_type != "all":
            return _browse_category(req_type, active_filters, sort_by, page, page_size)
        return {
            "query": "",
            "original_query": None,
            "corrected_query": None,
            "results": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "sources_status": {},
        }

    ranked, sources_status = _execute_parallel_search(clean_query, active_filters)
    filtered = [item for item in ranked if _matches_filters(item, active_filters)]

    corrected_query = None
    original_query = None
    effective_query = clean_query

    if allow_autocorrect and _results_are_weak(clean_query, filtered):
        suggestion = suggest_spell_correction(clean_query)
        if suggestion:
            corrected_ranked, corrected_status = _execute_parallel_search(suggestion, active_filters)
            corrected_filtered = [item for item in corrected_ranked if _matches_filters(item, active_filters)]
            if corrected_filtered:
                original_query = clean_query
                corrected_query = suggestion
                effective_query = suggestion
                filtered = corrected_filtered
                sources_status = corrected_status

    _record_search_log(effective_query)

    sorted_results = _apply_sort(filtered, sort_by)
    total = len(sorted_results)
    start = max(0, (page - 1) * page_size)
    end = start + page_size
    paginated = sorted_results[start:end]

    return {
        "query": effective_query,
        "original_query": original_query,
        "corrected_query": corrected_query,
        "results": [item.to_public_dict() for item in paginated],
        "total": total,
        "page": page,
        "page_size": page_size,
        "sources_status": sources_status,
    }


def lookup_item(item_id: str) -> dict[str, Any] | None:
    """Resolve an item ID (`provider:external_id`) from cache or upstream provider."""
    cached = cache.get(f"provider_item:{item_id}")
    if cached:
        return cached.to_public_dict()

    if ":" not in item_id:
        return None
    slug, external_id = item_id.split(":", 1)
    provider = PROVIDER_REGISTRY.get(slug)
    if not provider:
        return None

    item = provider.get_item(external_id)
    return item.to_public_dict() if item else None
