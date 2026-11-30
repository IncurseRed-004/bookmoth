"""Tests for download proxy security (allow-list, SSRF IP defense, size limit, streaming)."""

from unittest.mock import MagicMock, patch
import pytest
from rest_framework.test import APIClient

from catalog.providers.base import BaseProvider, DownloadResolution
from downloads.security import (
    UnsafeDownloadError,
    sanitize_filename,
    validate_download_url,
    validate_upstream_content_type,
)


def test_validate_download_url_enforces_https_allowlist_and_public_ip():
    with pytest.raises(UnsafeDownloadError):
        validate_download_url("http://www.gutenberg.org/file.epub", ("www.gutenberg.org",))

    with pytest.raises(UnsafeDownloadError):
        validate_download_url("https://evil.example.com/file.epub", ("www.gutenberg.org",))

    with pytest.raises(UnsafeDownloadError):
        validate_download_url("https://127.0.0.1/secret", ("127.0.0.1",))

    with patch("downloads.security.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]):
        ok = validate_download_url("https://www.gutenberg.org/ebooks/1342.epub", ("*.gutenberg.org",))
        assert ok.startswith("https://")


def test_validate_upstream_content_type_blocks_html_for_binary_books():
    with pytest.raises(UnsafeDownloadError):
        validate_upstream_content_type("epub", "text/html; charset=utf-8")
    with pytest.raises(UnsafeDownloadError):
        validate_upstream_content_type("pdf", "application/xhtml+xml; charset=utf-8")
    validate_upstream_content_type("epub", "application/epub+zip")


def test_sanitize_filename():
    assert sanitize_filename("../../etc/passwd.epub") == "etc_passwd.epub"


def test_download_proxy_enforces_size_limit_and_streams_cleanly():
    class FakeProvider(BaseProvider):
        slug = "fake"
        name = "Fake"
        allowed_download_domains = ("files.example.org",)

        def search(self, query, filters=None):
            return []

        def resolve_download(self, external_id, fmt=None):
            return DownloadResolution(
                url="https://files.example.org/book.epub",
                filename="Sample_Book.epub",
                mimetype="application/epub+zip",
            )

    client = APIClient()

    # 1. Oversized file returns 413
    oversized_resp = MagicMock()
    oversized_resp.status_code = 200
    oversized_resp.headers = {"content-length": str(600 * 1024 * 1024), "content-type": "application/epub+zip"}
    fake_http = MagicMock()

    with (
        patch.dict("downloads.views.PROVIDER_REGISTRY", {"fake": FakeProvider()}, clear=False),
        patch("downloads.views._open_validated_stream", return_value=(fake_http, oversized_resp)),
    ):
        r_big = client.get("/api/download/fake:1/?format=epub")
        assert r_big.status_code == 413

    # 2. Valid stream returns 200 with attachment header and no upstream URL leaked
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.headers = {"content-length": "10", "content-type": "application/epub+zip"}
    ok_resp.iter_bytes.return_value = [b"PK\x03\x04", b"abcdef"]

    with (
        patch.dict("downloads.views.PROVIDER_REGISTRY", {"fake": FakeProvider()}, clear=False),
        patch("downloads.views._open_validated_stream", return_value=(fake_http, ok_resp)),
    ):
        r_ok = client.get("/api/download/fake:1/?format=epub")
        assert r_ok.status_code == 200
        assert r_ok["Content-Disposition"] == 'attachment; filename="Sample_Book.epub"'
        assert "files.example.org" not in str(r_ok.headers)
        body = b"".join(r_ok.streaming_content)
        assert body == b"PK\x03\x04abcdef"

    # 3. Unsupported extension returns 400
    r_bad = client.get("/api/download/fake:1/?format=exe")
    assert r_bad.status_code == 400
