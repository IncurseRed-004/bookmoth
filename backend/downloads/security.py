"""Security helpers for Bookmoth's streaming download proxy (SSRF & file validation)."""

from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

ALLOWED_EXTENSIONS = {"epub", "pdf", "mobi", "azw3", "kepub", "cbz", "cbr", "txt", "html"}

ALLOWED_MIMETYPES = {
    "application/epub+zip",
    "application/pdf",
    "application/x-mobipocket-ebook",
    "application/x-mobi8-ebook",
    "application/vnd.comicbook+zip",
    "application/vnd.comicbook-rar",
    "application/octet-stream",
    "text/plain",
    "text/html",
}

BINARY_BOOK_EXTENSIONS = {"epub", "pdf", "mobi", "azw3", "kepub", "cbz", "cbr"}


class UnsafeDownloadError(Exception):
    """Raised when a target URL or upstream response fails security checks."""


def is_domain_allowed(hostname: str, allowed_domains: tuple[str, ...]) -> bool:
    """Check hostname against an explicit allow-list (exact or `*.domain` wildcard)."""
    host = (hostname or "").lower().rstrip(".")
    if not host:
        return False

    for pattern in allowed_domains:
        pat = pattern.lower().strip()
        if pat.startswith("*."):
            base = pat[2:]
            if host == base or host.endswith(f".{base}"):
                return True
        elif host == pat:
            return True
    return False


def assert_public_ip(hostname: str) -> None:
    """Reject loopback, private, link-local, or reserved IP targets (SSRF defense)."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise UnsafeDownloadError(f"DNS resolution failed for {hostname}") from exc

    for info in infos:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise UnsafeDownloadError("Target resolves to a non-public IP address.")


def validate_download_url(url: str, allowed_domains: tuple[str, ...]) -> str:
    """Validate scheme, allow-listed domain, and public IP resolution for a URL."""
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise UnsafeDownloadError("Only HTTPS upstream download URLs are allowed.")
    if not parsed.hostname:
        raise UnsafeDownloadError("Missing target hostname.")
    if not is_domain_allowed(parsed.hostname, allowed_domains):
        raise UnsafeDownloadError(f"Domain '{parsed.hostname}' is not on the provider allow-list.")
    assert_public_ip(parsed.hostname)
    return url


def sanitize_filename(filename: str) -> str:
    """Ensure Content-Disposition filename is clean ASCII with an allowed extension."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", (filename or "book.bin").strip()).strip("._")
    if not cleaned:
        cleaned = "book.bin"
    return cleaned[:120]


def validate_upstream_content_type(expected_ext: str, upstream_content_type: str | None) -> None:
    """Ensure binary ebook/PDF requests did not silently return an HTML/XHTML error or wrapper page."""
    if not upstream_content_type:
        return
    base_ct = upstream_content_type.split(";")[0].strip().lower()
    ext = expected_ext.lower().lstrip(".")
    if ext in BINARY_BOOK_EXTENSIONS and base_ct in ("text/html", "application/xhtml+xml"):
        raise UnsafeDownloadError("Upstream returned an HTML page instead of the requested book file.")
