"""Internet Archive provider for verified public-domain and openly licensed texts."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote, quote_plus

from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult

# Collections that commonly contain controlled digital lending (borrow-only) items.
LENDING_COLLECTIONS = {"inlibrary", "printdisabled", "internetarchivebooks"}

DOWNLOADABLE_EXTS = {
    ".epub": ("epub", "application/epub+zip"),
    ".pdf": ("pdf", "application/pdf"),
    ".cbz": ("cbz", "application/vnd.comicbook+zip"),
    ".cbr": ("cbr", "application/vnd.comicbook-rar"),
    ".txt": ("txt", "text/plain; charset=utf-8"),
}


def _has_open_license(license_url: str | None, collections: list[str] | str | None) -> tuple[bool, str]:
    """Return (is_open, license_label) using strict public-domain / open-license checks."""
    lic = (license_url or "").lower()
    col_list = [c.lower() for c in collections] if isinstance(collections, list) else ([collections.lower()] if collections else [])

    if "publicdomain" in lic or "zero/1.0" in lic:
        return True, "Public Domain"
    if "creativecommons.org/licenses/" in lic:
        return True, "Creative Commons (Open)"
    if any(c in ("gutenberg", "opensource", "arxiv", "opensource_media") for c in col_list) and not any(
        c in LENDING_COLLECTIONS for c in col_list
    ):
        return True, "Open / Public Domain"
    return False, "Borrow / Verify rights on Archive.org"


class InternetArchiveProvider(BaseProvider):
    """
    Internet Archive text & book provider.

    Strictly filters out lending-library / borrow-only items from direct downloads.
    """

    slug = "internet_archive"
    name = "Internet Archive"
    cache_ttl_seconds = 6 * 3600
    allowed_download_domains = ("archive.org", "*.archive.org")
    supported_types = ("book", "comic", "textbook")

    SEARCH_URL = "https://archive.org/advancedsearch.php"
    METADATA_URL = "https://archive.org/metadata/"

    def _safe_formats_from_doc(self, raw_formats: list[str] | str | None, identifier: str) -> list[dict[str, Any]]:
        if not raw_formats:
            return []
        fmt_list = raw_formats if isinstance(raw_formats, list) else [raw_formats]
        normalized_types: list[str] = []
        lower_set = {f.lower() for f in fmt_list}

        if any("epub" in f for f in lower_set):
            normalized_types.append("epub")
        if any("pdf" in f for f in lower_set):
            normalized_types.append("pdf")
        if any("cbz" in f for f in lower_set):
            normalized_types.append("cbz")
        if any("cbr" in f for f in lower_set):
            normalized_types.append("cbr")
        if any("text" in f or "djvutxt" in f for f in lower_set):
            normalized_types.append("txt")

        # Exact filenames are resolved via /metadata/{identifier} when downloading.
        return [{"type": t, "size": None} for t in normalized_types]

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        req_type = (filters or {}).get("type")
        if req_type == "comic":
            ia_query = f"({query.strip()}) AND mediatype:texts AND collection:comics"
        elif req_type == "textbook":
            ia_query = f"({query.strip()}) AND mediatype:texts AND (subject:textbook OR title:textbook OR collection:opensource)"
        else:
            ia_query = f"({query.strip()}) AND mediatype:texts"

        params = (
            f"q={quote_plus(ia_query)}"
            "&fl[]=identifier,title,creator,year,format,licenseurl,mediatype,collection,language"
            "&rows=15&output=json"
        )
        url = f"{self.SEARCH_URL}?{params}"

        with self.make_client() as client:
            resp = client.get(url)
            resp.raise_for_status()
            docs = (resp.json().get("response") or {}).get("docs") or []

        results: list[NormalizedResult] = []
        for doc in docs:
            identifier = doc.get("identifier")
            if not identifier:
                continue

            title = doc.get("title") or "Untitled"
            if isinstance(title, list):
                title = title[0]
            creator = doc.get("creator") or []
            authors = creator if isinstance(creator, list) else [str(creator)]

            year_raw = doc.get("year")
            year = int(year_raw) if isinstance(year_raw, (int, str)) and str(year_raw).isdigit() else None

            collections = doc.get("collection") or []
            col_list = [c.lower() for c in collections] if isinstance(collections, list) else [str(collections).lower()]
            is_lending = any(c in LENDING_COLLECTIONS for c in col_list)
            is_open, license_label = _has_open_license(doc.get("licenseurl"), collections)

            formats = self._safe_formats_from_doc(doc.get("format"), identifier)
            download_available = is_open and not is_lending and bool(formats)

            if is_lending and not is_open:
                access = "borrow_only"
            elif download_available:
                access = "direct"
            else:
                access = "read_online"

            if "comics" in col_list or req_type == "comic":
                item_type = "comic"
            elif req_type == "textbook":
                item_type = "textbook"
            else:
                item_type = "book"
            lang_raw = doc.get("language") or "en"
            lang = (lang_raw[0] if isinstance(lang_raw, list) else str(lang_raw))[:2].lower()

            item = NormalizedResult(
                id=f"{self.slug}:{identifier}",
                title=str(title).strip(),
                authors=[a.strip() for a in authors if str(a).strip()],
                year=year,
                language=lang or "en",
                type=item_type,
                cover_url=f"https://archive.org/services/img/{quote(identifier)}",
                description=None,
                source_name=self.name,
                license_label=license_label,
                attribution=f"Internet Archive ({identifier})",
                formats=formats if download_available else [],
                download_available=download_available,
                access=access,
                read_url=f"https://archive.org/details/{quote(identifier)}",
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def _fetch_metadata(self, identifier: str) -> dict[str, Any] | None:
        cache_key = f"ia_metadata:{identifier}"
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

        with self.make_client(timeout=6.0) as client:
            resp = client.get(f"{self.METADATA_URL}{quote(identifier)}")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            data = resp.json()
            cache.set(cache_key, data, timeout=24 * 3600)
            return data

    def get_item(self, external_id: str) -> NormalizedResult | None:
        cached = cache.get(f"provider_item:{self.slug}:{external_id}")
        if cached:
            return cached

        meta = self._fetch_metadata(external_id)
        if not meta or not meta.get("metadata"):
            return None

        md = meta["metadata"]
        is_restricted = str(md.get("access-restricted-item", "")).lower() == "true"
        collections = md.get("collection") or []
        is_open, license_label = _has_open_license(md.get("licenseurl"), collections)

        title = md.get("title") or external_id
        if isinstance(title, list):
            title = title[0]
        creator = md.get("creator") or []
        authors = creator if isinstance(creator, list) else [str(creator)]

        item = NormalizedResult(
            id=f"{self.slug}:{external_id}",
            title=str(title),
            authors=[str(a) for a in authors],
            description=md.get("description") if isinstance(md.get("description"), str) else None,
            cover_url=f"https://archive.org/services/img/{quote(external_id)}",
            source_name=self.name,
            license_label=license_label,
            attribution=f"Internet Archive ({external_id})",
            formats=[],
            download_available=is_open and not is_restricted,
            access="direct" if (is_open and not is_restricted) else ("borrow_only" if is_restricted else "read_online"),
            read_url=f"https://archive.org/details/{quote(external_id)}",
        )
        cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
        return item

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        meta = self._fetch_metadata(external_id)
        if not meta:
            return None

        md = meta.get("metadata") or {}
        if str(md.get("access-restricted-item", "")).lower() == "true":
            return None

        is_open, _ = _has_open_license(md.get("licenseurl"), md.get("collection"))
        col_raw = md.get("collection") or []
        col_list = [c.lower() for c in col_raw] if isinstance(col_raw, list) else [str(col_raw).lower()]
        if any(c in LENDING_COLLECTIONS for c in col_list) and not is_open:
            return None
        if not is_open:
            return None

        requested = fmt.lower().strip() if fmt else None
        candidates: list[tuple[str, str, str, int | None]] = []

        for f in meta.get("files") or []:
            name = f.get("name") or ""
            lower_name = name.lower()
            # Never serve encrypted or lending-only files
            if "encrypted" in lower_name or "_lending" in lower_name:
                continue
            for ext, (fmt_type, mimetype) in DOWNLOADABLE_EXTS.items():
                if lower_name.endswith(ext):
                    if requested and fmt_type != requested:
                        continue
                    size_val = int(f["size"]) if str(f.get("size", "")).isdigit() else None
                    candidates.append((fmt_type, name, mimetype, size_val))
                    break

        if not candidates:
            return None

        priority = ["epub", "pdf", "cbz", "cbr", "txt"]
        candidates.sort(key=lambda c: priority.index(c[0]) if c[0] in priority else 99)
        _, filename, mimetype, size_val = candidates[0]
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", filename.split("/")[-1])

        return DownloadResolution(
            url=f"https://archive.org/download/{quote(external_id)}/{quote(filename)}",
            filename=safe_name,
            mimetype=mimetype,
            expected_size=size_val,
        )
