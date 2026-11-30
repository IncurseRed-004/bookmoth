"""Base provider interface and normalized data models for Bookmoth catalog sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

import httpx
from django.conf import settings

ItemType = Literal["book", "comic", "manga", "manhwa", "textbook", "paper", "webnovel"]
AccessType = Literal["direct", "account_required", "read_online", "borrow_only"]


@dataclass
class NormalizedResult:
    """
    Canonical representation returned by every Bookmoth provider.

    Note: `formats` may temporarily carry a `"url"` key internally on the backend
    (for resolving downloads or caching), which `to_public_dict()` always strips
    before returning JSON to the frontend.
    """

    id: str  # Format: "<provider_slug>:<external_id>"
    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    language: str = "en"
    type: ItemType = "book"
    cover_url: str | None = None
    description: str | None = None
    source_name: str = ""
    license_label: str = "Unknown – verify"
    attribution: str = ""
    formats: list[dict[str, Any]] = field(default_factory=list)
    download_available: bool = False
    access: AccessType = "read_online"
    read_url: str | None = None
    relevance_score: float = 0.0
    is_best_match: bool = False
    badge: str | None = None
    alternate_ids: list[str] = field(default_factory=list)

    def to_public_dict(self) -> dict[str, Any]:
        """Serialize to a public API dict without exposing internal source download URLs."""
        data = asdict(self)
        data["formats"] = [
            {"type": fmt.get("type", ""), "size": fmt.get("size")}
            for fmt in self.formats
            if fmt.get("type")
        ]
        # Only return read_url for non-direct items or explicit online reading links;
        # download URLs are never exposed here.
        return data


@dataclass
class DownloadResolution:
    """Direct file details resolved by a provider for streaming through Bookmoth."""

    url: str
    filename: str
    mimetype: str
    expected_size: int | None = None


class BaseProvider(ABC):
    """Abstract base class that every Bookmoth source provider must implement."""

    slug: str = ""
    name: str = ""
    cache_ttl_seconds: int = 6 * 3600  # 6 hours default
    allowed_download_domains: tuple[str, ...] = ()
    supported_types: tuple[ItemType, ...] = ("book",)

    def get_headers(self) -> dict[str, str]:
        """Return polite HTTP headers with Bookmoth's descriptive User-Agent."""
        return {
            "User-Agent": settings.BOOKMOTH_USER_AGENT,
            "Accept": "application/json, application/xml, text/xml;q=0.9, */*;q=0.8",
        }

    def make_client(self, timeout: float | None = None) -> httpx.Client:
        """Create a configured httpx.Client with timeout, redirects, and User-Agent."""
        effective_timeout = timeout or getattr(settings, "BOOKMOTH_PROVIDER_TIMEOUT_SECONDS", 5.0)
        return httpx.Client(
            headers=self.get_headers(),
            timeout=effective_timeout,
            follow_redirects=True,
        )

    @abstractmethod
    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        """Search the upstream source and return normalized results."""

    @abstractmethod
    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        """Resolve an item ID and optional format to a direct legal download URL."""

    def get_item(self, external_id: str) -> NormalizedResult | None:
        """Fetch a single item by external_id if supported by the provider."""
        return None
