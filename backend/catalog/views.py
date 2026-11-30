"""API views for catalog search, suggestions, and item details."""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalog.models import CuratedResource, SearchLog
from catalog.providers.curated import CuratedProvider
from catalog.services import lookup_item, search_all_providers
from catalog.suggestions import get_autocomplete_suggestions

POPULAR_CLASSICS = [
    {
        "id": "standard_ebooks:ebooks/jane-austen/pride-and-prejudice",
        "title": "Pride and Prejudice",
        "authors": ["Jane Austen"],
        "year": 1813,
        "language": "en",
        "type": "book",
        "cover_url": "https://standardebooks.org/images/covers/jane-austen_pride-and-prejudice-cover.jpg",
        "description": "Jane Austen's beloved comedy of manners following Elizabeth Bennet and Fitzwilliam Darcy.",
        "source_name": "Standard Ebooks",
        "license_label": "Public Domain (CC0 Typography)",
        "attribution": "Standard Ebooks / Project Gutenberg",
        "formats": [{"type": "epub", "size": None}, {"type": "azw3", "size": None}, {"type": "kepub", "size": None}],
        "download_available": True,
        "access": "direct",
        "read_url": "https://standardebooks.org/ebooks/jane-austen/pride-and-prejudice",
        "badge": "Popular classic",
    },
    {
        "id": "standard_ebooks:ebooks/mary-shelley/frankenstein",
        "title": "Frankenstein",
        "authors": ["Mary Shelley"],
        "year": 1818,
        "language": "en",
        "type": "book",
        "cover_url": "https://standardebooks.org/images/covers/mary-shelley_frankenstein-cover.jpg",
        "description": "Mary Shelley's pioneering gothic science fiction novel about Victor Frankenstein and his creation.",
        "source_name": "Standard Ebooks",
        "license_label": "Public Domain (CC0 Typography)",
        "attribution": "Standard Ebooks / Project Gutenberg",
        "formats": [{"type": "epub", "size": None}, {"type": "azw3", "size": None}, {"type": "kepub", "size": None}],
        "download_available": True,
        "access": "direct",
        "read_url": "https://standardebooks.org/ebooks/mary-shelley/frankenstein",
        "badge": "Popular classic",
    },
    {
        "id": "standard_ebooks:ebooks/bram-stoker/dracula",
        "title": "Dracula",
        "authors": ["Bram Stoker"],
        "year": 1897,
        "language": "en",
        "type": "book",
        "cover_url": "https://standardebooks.org/images/covers/bram-stoker_dracula-cover.jpg",
        "description": "Bram Stoker's epistolary gothic classic introducing Count Dracula.",
        "source_name": "Standard Ebooks",
        "license_label": "Public Domain (CC0 Typography)",
        "attribution": "Standard Ebooks / Project Gutenberg",
        "formats": [{"type": "epub", "size": None}, {"type": "azw3", "size": None}, {"type": "kepub", "size": None}],
        "download_available": True,
        "access": "direct",
        "read_url": "https://standardebooks.org/ebooks/bram-stoker/dracula",
        "badge": "Popular classic",
    },
    {
        "id": "standard_ebooks:ebooks/herman-melville/moby-dick",
        "title": "Moby-Dick",
        "authors": ["Herman Melville"],
        "year": 1851,
        "language": "en",
        "type": "book",
        "cover_url": "https://standardebooks.org/images/covers/herman-melville_moby-dick-cover.jpg",
        "description": "Ishmael's voyage aboard the whaling ship Pequod under Captain Ahab.",
        "source_name": "Standard Ebooks",
        "license_label": "Public Domain (CC0 Typography)",
        "attribution": "Standard Ebooks / Project Gutenberg",
        "formats": [{"type": "epub", "size": None}, {"type": "azw3", "size": None}, {"type": "kepub", "size": None}],
        "download_available": True,
        "access": "direct",
        "read_url": "https://standardebooks.org/ebooks/herman-melville/moby-dick",
        "badge": "Popular classic",
    },
    {
        "id": "standard_ebooks:ebooks/arthur-conan-doyle/the-adventures-of-sherlock-holmes",
        "title": "The Adventures of Sherlock Holmes",
        "authors": ["Arthur Conan Doyle"],
        "year": 1892,
        "language": "en",
        "type": "book",
        "cover_url": "https://standardebooks.org/images/covers/arthur-conan-doyle_the-adventures-of-sherlock-holmes-cover.jpg",
        "description": "Twelve classic detective mysteries featuring Sherlock Holmes and Dr. Watson.",
        "source_name": "Standard Ebooks",
        "license_label": "Public Domain (CC0 Typography)",
        "attribution": "Standard Ebooks / Project Gutenberg",
        "formats": [{"type": "epub", "size": None}, {"type": "azw3", "size": None}, {"type": "kepub", "size": None}],
        "download_available": True,
        "access": "direct",
        "read_url": "https://standardebooks.org/ebooks/arthur-conan-doyle/the-adventures-of-sherlock-holmes",
        "badge": "Popular classic",
    },
    {
        "id": "standard_ebooks:ebooks/charlotte-bronte/jane-eyre",
        "title": "Jane Eyre",
        "authors": ["Charlotte Bronte"],
        "year": 1847,
        "language": "en",
        "type": "book",
        "cover_url": "https://standardebooks.org/images/covers/charlotte-bronte_jane-eyre-cover.jpg",
        "description": "Charlotte Bronte's enduring gothic romance and coming-of-age classic.",
        "source_name": "Standard Ebooks",
        "license_label": "Public Domain (CC0 Typography)",
        "attribution": "Standard Ebooks / Project Gutenberg",
        "formats": [{"type": "epub", "size": None}, {"type": "azw3", "size": None}, {"type": "kepub", "size": None}],
        "download_available": True,
        "access": "direct",
        "read_url": "https://standardebooks.org/ebooks/charlotte-bronte/jane-eyre",
        "badge": "Popular classic",
    },
]


@api_view(["GET"])
def featured_catalog(request):
    """Return curated featured classics and OpenStax textbooks for the Home page."""
    curated_provider = CuratedProvider()
    openstax_rows = CuratedResource.objects.filter(
        source_slug="openstax", is_active=True
    ).order_by("id")[:6]
    textbooks = [curated_provider._to_normalized(r).to_public_dict() for r in openstax_rows]

    return Response(
        {
            "classics": POPULAR_CLASSICS,
            "textbooks": textbooks,
        }
    )


@api_view(["GET"])
def search_catalog(request):
    """Aggregated, deduplicated, and ranked search across legal providers."""
    query = request.query_params.get("q", "").strip()
    year_from_raw = request.query_params.get("year_from", "").strip()
    year_to_raw = request.query_params.get("year_to", "").strip()

    filters = {
        "type": request.query_params.get("type", "").strip(),
        "lang": request.query_params.get("lang", "").strip(),
        "format": request.query_params.get("format", "").strip(),
        "year_from": int(year_from_raw) if year_from_raw.isdigit() else None,
        "year_to": int(year_to_raw) if year_to_raw.isdigit() else None,
    }
    sort_by = request.query_params.get("sort", "best").strip() or "best"
    allow_autocorrect = request.query_params.get("exact", "").strip() not in ("1", "true")
    try:
        page = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        page = 1

    payload = search_all_providers(
        query=query,
        filters=filters,
        sort_by=sort_by,
        page=page,
        allow_autocorrect=allow_autocorrect,
    )
    return Response(payload)


@api_view(["GET"])
def suggest_titles(request):
    """Debounced autocomplete suggestions combining local popular, Open Library, and Gutendex."""
    query = request.query_params.get("q", "").strip()
    suggestions = get_autocomplete_suggestions(query)
    return Response({"query": query, "suggestions": suggestions})


@api_view(["GET"])
def popular_searches(request):
    """Return top popular searches recorded in SearchLog."""
    rows = list(SearchLog.objects.order_by("-search_count", "-last_searched_at").values("query", "search_count")[:8])
    return Response({"popular": rows})


@api_view(["GET"])
def item_detail(request, item_id: str):
    """Return normalized metadata for a single `<provider>:<external_id>` item."""
    item = lookup_item(item_id)
    if not item:
        return Response({"detail": "Item not found.", "id": item_id}, status=404)
    return Response(item)
