"""Autocomplete suggestions and fuzzy 'Did you mean' query autocorrection."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import re
from typing import Any
from urllib.parse import quote_plus

import httpx
from django.conf import settings
from django.core.cache import cache
from rapidfuzz import fuzz, process

from catalog.models import CuratedResource, SearchLog

# Popular canonical titles and authors for instant offline suggestions and typo correction.
POPULAR_VOCABULARY: list[dict[str, str]] = [
    {"title": "Pride and Prejudice", "author": "Jane Austen", "source": "Popular Classics"},
    {"title": "Sense and Sensibility", "author": "Jane Austen", "source": "Popular Classics"},
    {"title": "Emma", "author": "Jane Austen", "source": "Popular Classics"},
    {"title": "Frankenstein", "author": "Mary Shelley", "source": "Popular Classics"},
    {"title": "Dracula", "author": "Bram Stoker", "source": "Popular Classics"},
    {"title": "Moby-Dick", "author": "Herman Melville", "source": "Popular Classics"},
    {"title": "Jane Eyre", "author": "Charlotte Bronte", "source": "Popular Classics"},
    {"title": "Wuthering Heights", "author": "Emily Bronte", "source": "Popular Classics"},
    {"title": "The Adventures of Sherlock Holmes", "author": "Arthur Conan Doyle", "source": "Popular Classics"},
    {"title": "Alice's Adventures in Wonderland", "author": "Lewis Carroll", "source": "Popular Classics"},
    {"title": "The Odyssey", "author": "Homer", "source": "Popular Classics"},
    {"title": "The Iliad", "author": "Homer", "source": "Popular Classics"},
    {"title": "War and Peace", "author": "Leo Tolstoy", "source": "Popular Classics"},
    {"title": "Crime and Punishment", "author": "Fyodor Dostoevsky", "source": "Popular Classics"},
    {"title": "The Great Gatsby", "author": "F. Scott Fitzgerald", "source": "Popular Classics"},
    {"title": "The Picture of Dorian Gray", "author": "Oscar Wilde", "source": "Popular Classics"},
    {"title": "The Count of Monte Cristo", "author": "Alexandre Dumas", "source": "Popular Classics"},
    {"title": "Les Miserables", "author": "Victor Hugo", "source": "Popular Classics"},
    {"title": "A Tale of Two Cities", "author": "Charles Dickens", "source": "Popular Classics"},
    {"title": "Great Expectations", "author": "Charles Dickens", "source": "Popular Classics"},
    {"title": "The Art of War", "author": "Sun Tzu", "source": "Popular Classics"},
    {"title": "Meditations", "author": "Marcus Aurelius", "source": "Popular Classics"},
    {"title": "The Republic", "author": "Plato", "source": "Popular Classics"},
    {"title": "Don Quixote", "author": "Miguel de Cervantes", "source": "Popular Classics"},
    {"title": "The War of the Worlds", "author": "H. G. Wells", "source": "Popular Classics"},
    {"title": "The Time Machine", "author": "H. G. Wells", "source": "Popular Classics"},
    {"title": "Attention Is All You Need", "author": "Ashish Vaswani et al.", "source": "arXiv"},
    {"title": "Machine Learning", "author": "Research & Textbooks", "source": "Catalog"},
    {"title": "Quantum Computing", "author": "Research & Textbooks", "source": "Catalog"},
    {"title": "Superman Golden Age", "author": "Public Domain Comics", "source": "Comics"},
]


def _local_vocabulary() -> list[dict[str, str]]:
    cached = cache.get("bookmoth_vocab")
    if cached is not None:
        return cached

    entries = list(POPULAR_VOCABULARY)
    seen = {e["title"].lower() for e in entries}

    for row in CuratedResource.objects.filter(is_active=True).only("title", "authors", "source_name"):
        if row.title.lower() not in seen:
            seen.add(row.title.lower())
            entries.append(
                {
                    "title": row.title,
                    "author": ", ".join(row.authors or []) or row.source_name,
                    "source": row.source_name,
                }
            )

    for log in SearchLog.objects.filter(search_count__gte=2)[:30]:
        if log.query.lower() not in seen:
            seen.add(log.query.lower())
            entries.append({"title": log.query, "author": "Popular search", "source": "Trending"})

    cache.set("bookmoth_vocab", entries, timeout=1800)
    return entries


def _fetch_openlibrary_suggestions(query: str) -> list[dict[str, str]]:
    cache_key = f"suggest_ol:{query.lower()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        headers = {"User-Agent": settings.BOOKMOTH_USER_AGENT}
        with httpx.Client(headers=headers, timeout=2.2) as client:
            resp = client.get(
                f"https://openlibrary.org/search.json?q={quote_plus(query)}&limit=5&fields=title,author_name"
            )
            resp.raise_for_status()
            docs = resp.json().get("docs") or []
    except Exception:
        return []

    out = [
        {
            "title": (d.get("title") or "").strip(),
            "author": ", ".join((d.get("author_name") or [])[:2]),
            "source": "Open Library",
        }
        for d in docs
        if d.get("title")
    ]
    cache.set(cache_key, out, timeout=3600)
    return out


def _fetch_gutendex_suggestions(query: str) -> list[dict[str, str]]:
    cache_key = f"suggest_gx:{query.lower()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        headers = {"User-Agent": settings.BOOKMOTH_USER_AGENT}
        with httpx.Client(headers=headers, timeout=2.2) as client:
            resp = client.get(f"https://gutendex.com/books/?search={quote_plus(query)}")
            resp.raise_for_status()
            rows = resp.json().get("results") or []
    except Exception:
        return []

    out = [
        {
            "title": (r.get("title") or "").strip(),
            "author": ", ".join(a.get("name", "") for a in (r.get("authors") or [])[:2] if a.get("name")),
            "source": "Project Gutenberg",
        }
        for r in rows[:4]
        if r.get("title")
    ]
    cache.set(cache_key, out, timeout=6 * 3600)
    return out


def get_autocomplete_suggestions(query: str, limit: int = 8) -> list[dict[str, str]]:
    """Combine local popular titles, Open Library, and Gutendex into fast deduplicated suggestions."""
    clean = query.strip()
    if len(clean) < 2:
        return []

    local_vocab = _local_vocabulary()
    q_lower = clean.lower()

    # Fast local prefix/substring/fuzzy hits first
    scored_local: list[tuple[float, dict[str, str]]] = []
    for entry in local_vocab:
        t_lower = entry["title"].lower()
        a_lower = entry["author"].lower()
        if t_lower.startswith(q_lower):
            scored_local.append((100.0, entry))
        elif q_lower in t_lower or q_lower in a_lower:
            scored_local.append((85.0, entry))
        else:
            sim = fuzz.WRatio(q_lower, t_lower)
            if sim >= 72:
                scored_local.append((sim * 0.8, entry))

    scored_local.sort(key=lambda pair: pair[0], reverse=True)
    combined = [entry for _, entry in scored_local[:5]]

    # Fetch remote suggestions in parallel with short timeout
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_ol = pool.submit(_fetch_openlibrary_suggestions, clean)
        f_gx = pool.submit(_fetch_gutendex_suggestions, clean)
        for fut in (f_ol, f_gx):
            try:
                combined.extend(fut.result(timeout=2.5))
            except Exception:
                pass

    deduped: list[dict[str, str]] = []
    seen_titles: set[str] = set()
    for item in combined:
        norm = re.sub(r"\s+", " ", item["title"].strip().lower())
        if not norm or norm in seen_titles:
            continue
        seen_titles.add(norm)
        deduped.append(item)
        if len(deduped) >= limit:
            break

    return deduped


def suggest_spell_correction(query: str) -> str | None:
    """
    Find a strong fuzzy correction for a misspelled query against known titles/authors.
    Returns None if no confident correction differs from the input query.
    """
    clean = re.sub(r"\s+", " ", query.strip())
    if len(clean) < 4:
        return None

    vocab = _local_vocabulary()
    titles = [entry["title"] for entry in vocab]
    # Also include distinct author names
    authors = [entry["author"] for entry in vocab if entry["author"] not in ("Popular search", "Research & Textbooks", "Public Domain Comics")]
    candidates = list(dict.fromkeys(titles + authors))
    if not candidates:
        return None

    match = process.extractOne(clean, candidates, scorer=fuzz.WRatio, score_cutoff=72)
    if not match:
        return None

    best_text, _, _ = match
    if best_text.lower() == clean.lower():
        return None
    return best_text
