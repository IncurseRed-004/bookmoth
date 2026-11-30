"""Tests for ranking, fuzzy deduplication, autocorrect, suggestions, and search API."""

from unittest.mock import patch
import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from catalog.models import CuratedResource
from catalog.providers.base import NormalizedResult
from catalog.ranking import rank_and_deduplicate


def test_rank_and_deduplicate_merges_formats_and_enriches_cover():
    se = NormalizedResult(
        id="standard_ebooks:ebooks/jane-austen/pride-and-prejudice",
        title="Pride and Prejudice",
        authors=["Jane Austen"],
        source_name="Standard Ebooks",
        license_label="Public Domain (CC0 Typography)",
        formats=[{"type": "epub", "size": None}, {"type": "azw3", "size": None}],
        download_available=True,
        access="direct",
    )
    gx = NormalizedResult(
        id="gutendex:1342",
        title="Pride and Prejudice",
        authors=["Austen, Jane"],
        cover_url="https://www.gutenberg.org/cover.jpg",
        description="A classic novel.",
        source_name="Project Gutenberg",
        license_label="Public Domain",
        formats=[{"type": "epub", "size": None}, {"type": "mobi", "size": None}],
        download_available=True,
        access="direct",
    )
    ol = NormalizedResult(
        id="openlibrary:OL1W",
        title="Pride and Prejudice",
        authors=["Jane Austen"],
        year=1813,
        cover_url="https://covers.openlibrary.org/b/id/1-M.jpg",
        source_name="Open Library",
        license_label="Borrow only (Open Library)",
        formats=[],
        download_available=False,
        access="borrow_only",
    )

    ranked = rank_and_deduplicate("pride and prejudice", [ol, gx, se])
    assert len(ranked) == 1
    top = ranked[0]
    assert top.is_best_match is True
    assert top.badge == "Best match"
    assert top.year == 1813
    assert top.cover_url is not None
    fmt_types = {f["type"] for f in top.formats}
    assert {"epub", "azw3", "mobi"}.issubset(fmt_types)


@pytest.mark.django_db
def test_search_endpoint_autocorrect_and_exact_bypass():
    CuratedResource.objects.create(
        slug_id="openstax:calculus-volume-1",
        title="Calculus Volume 1",
        authors=["Gilbert Strang"],
        subject="Mathematics",
        year=2016,
        type="textbook",
        source_slug="openstax",
        source_name="OpenStax",
        license_label="CC BY-NC-SA 4.0",
        pdf_url="https://assets.openstax.org/oscms-prodcms/media/documents/calculus-volume-1_-_WEB.pdf",
        access="direct",
        badge="Best for textbooks (PDF)",
    )

    fake_book = NormalizedResult(
        id="gutendex:1342",
        title="Pride and Prejudice",
        authors=["Austen, Jane"],
        source_name="Project Gutenberg",
        license_label="Public Domain",
        formats=[{"type": "epub", "size": None}],
        download_available=True,
        access="direct",
    )

    def mock_parallel(query, filters):
        if "pride" in query.lower():
            return [fake_book], {"gutendex": "ok"}
        return [], {"gutendex": "ok"}

    client = APIClient()
    with patch("catalog.services._execute_parallel_search", side_effect=mock_parallel):
        res = client.get("/api/search/?q=prde+and+prejudise")
        assert res.status_code == 200
        data = res.json()
        assert data["corrected_query"] == "Pride and Prejudice"
        assert data["original_query"] == "prde and prejudise"
        assert data["total"] == 1

        res_exact = client.get("/api/search/?q=prde+and+prejudise&exact=1")
        assert res_exact.status_code == 200
        assert res_exact.json()["corrected_query"] is None
        assert res_exact.json()["total"] == 0


@pytest.mark.django_db
def test_suggest_and_featured_endpoints():
    cache.clear()
    CuratedResource.objects.create(
        slug_id="openstax:biology-2e",
        title="Biology 2e",
        authors=["Mary Ann Clark"],
        type="textbook",
        source_slug="openstax",
        source_name="OpenStax",
        access="direct",
        pdf_url="https://assets.openstax.org/bio.pdf",
        badge="Best for textbooks (PDF)",
    )

    client = APIClient()
    with (
        patch("catalog.suggestions._fetch_openlibrary_suggestions", return_value=[]),
        patch("catalog.suggestions._fetch_gutendex_suggestions", return_value=[]),
    ):
        sug = client.get("/api/suggest/?q=biol")
        assert sug.status_code == 200
        titles = [s["title"] for s in sug.json()["suggestions"]]
        assert "Biology 2e" in titles

    feat = client.get("/api/featured/")
    assert feat.status_code == 200
    assert len(feat.json()["classics"]) >= 1
    assert len(feat.json()["textbooks"]) >= 1

    # Category browse with empty q
    browse_tb = client.get("/api/search/?type=textbook")
    assert browse_tb.status_code == 200 and browse_tb.json()["total"] >= 1
    browse_wn = client.get("/api/search/?type=webnovel")
    assert browse_wn.status_code == 200 and browse_wn.json()["total"] == 4
