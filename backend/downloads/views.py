"""Secure streaming download proxy views."""

from __future__ import annotations

from urllib.parse import urljoin

import httpx
from django.conf import settings
from django.core.cache import cache
from django.http import StreamingHttpResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalog.providers import PROVIDER_REGISTRY
from catalog.providers.base import BaseProvider, DownloadResolution
from downloads.security import (
    ALLOWED_EXTENSIONS,
    UnsafeDownloadError,
    sanitize_filename,
    validate_download_url,
    validate_upstream_content_type,
)

MAX_REDIRECTS = 5
STREAM_CHUNK_SIZE = 64 * 1024  # 64 KB chunks


def _resolve_candidates(
    item_id: str, requested_fmt: str | None
) -> list[tuple[BaseProvider, DownloadResolution]]:
    """
    Return ordered (provider, resolution) candidates for an item: primary provider
    first, followed by any deduplicated alternate providers supporting the format.
    """
    candidates: list[tuple[BaseProvider, DownloadResolution]] = []
    if ":" not in item_id:
        return candidates

    slug, external_id = item_id.split(":", 1)
    primary_provider = PROVIDER_REGISTRY.get(slug)
    if primary_provider:
        res = primary_provider.resolve_download(external_id, requested_fmt)
        if res:
            candidates.append((primary_provider, res))

    cached_item = cache.get(f"provider_item:{item_id}")
    if cached_item and getattr(cached_item, "alternate_ids", None):
        for alt_id in cached_item.alternate_ids:
            if ":" not in alt_id:
                continue
            alt_slug, alt_ext_id = alt_id.split(":", 1)
            alt_provider = PROVIDER_REGISTRY.get(alt_slug)
            if not alt_provider:
                continue
            res = alt_provider.resolve_download(alt_ext_id, requested_fmt)
            if res:
                candidates.append((alt_provider, res))

    return candidates


def _all_allowed_domains(primary: BaseProvider) -> tuple[str, ...]:
    """Return allowed domains for the resolving provider."""
    return primary.allowed_download_domains


def _open_validated_stream(
    initial_url: str,
    allowed_domains: tuple[str, ...],
    headers: dict[str, str],
) -> tuple[httpx.Client, httpx.Response]:
    """
    Open a streaming response while manually validating every redirect hop against
    the domain allow-list and public-IP check (prevents SSRF via open redirects).
    """
    current_url = validate_download_url(initial_url, allowed_domains)
    timeout = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)
    client = httpx.Client(headers=headers, timeout=timeout, follow_redirects=False)

    try:
        for _ in range(MAX_REDIRECTS + 1):
            req = client.build_request("GET", current_url)
            resp = client.send(req, stream=True)
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("location")
                resp.close()
                if not location:
                    raise UnsafeDownloadError("Redirect missing Location header.")
                next_url = urljoin(current_url, location)
                current_url = validate_download_url(next_url, allowed_domains)
                continue
            return client, resp

        raise UnsafeDownloadError("Too many upstream redirects.")
    except Exception:
        client.close()
        raise


@api_view(["GET"])
def download_item(request, item_id: str):
    """
    Stream a legal book/comic/paper directly through Bookmoth.

    The upstream source URL is resolved and validated server-side and is never
    returned in JSON or headers to the client.
    """
    requested_fmt = (request.query_params.get("format") or "").strip().lower() or None
    if requested_fmt and requested_fmt not in ALLOWED_EXTENSIONS:
        return Response({"detail": f"Unsupported format '{requested_fmt}'."}, status=400)

    candidates = _resolve_candidates(item_id, requested_fmt)
    if not candidates:
        return Response(
            {"detail": "No direct legal download available for this item or format."},
            status=404,
        )

    max_bytes = getattr(settings, "BOOKMOTH_MAX_DOWNLOAD_BYTES", 150 * 1024 * 1024)
    headers = {"User-Agent": settings.BOOKMOTH_USER_AGENT}

    chosen_client = None
    chosen_resp = None
    chosen_res = None
    last_error_response = None

    for provider, resolution in candidates:
        if not provider.allowed_download_domains:
            last_error_response = Response(
                {"detail": "This source only supports reading online on the source website."},
                status=403,
            )
            continue

        allowed_domains = _all_allowed_domains(provider)
        try:
            client, upstream_resp = _open_validated_stream(resolution.url, allowed_domains, headers)
        except UnsafeDownloadError as exc:
            last_error_response = Response(
                {"detail": f"Download blocked by security policy: {exc}"}, status=403
            )
            continue
        except httpx.TimeoutException:
            last_error_response = Response({"detail": "Upstream file server timed out."}, status=504)
            continue
        except httpx.HTTPError:
            last_error_response = Response({"detail": "Failed to reach upstream file server."}, status=502)
            continue

        if upstream_resp.status_code >= 400:
            status_code = 404 if upstream_resp.status_code == 404 else 502
            upstream_resp.close()
            client.close()
            last_error_response = Response(
                {"detail": "Upstream file could not be retrieved."}, status=status_code
            )
            continue

        content_length_hdr = upstream_resp.headers.get("content-length")
        if content_length_hdr and content_length_hdr.isdigit():
            if int(content_length_hdr) > max_bytes:
                upstream_resp.close()
                client.close()
                return Response(
                    {
                        "detail": f"File exceeds maximum allowed download size ({max_bytes // (1024 * 1024)} MB)."
                    },
                    status=413,
                )

        ext = resolution.filename.rsplit(".", 1)[-1] if "." in resolution.filename else ""
        try:
            validate_upstream_content_type(ext, upstream_resp.headers.get("content-type"))
        except UnsafeDownloadError as exc:
            upstream_resp.close()
            client.close()
            last_error_response = Response({"detail": str(exc)}, status=502)
            continue

        chosen_client = client
        chosen_resp = upstream_resp
        chosen_res = resolution
        break

    if not chosen_client or not chosen_resp or not chosen_res:
        return last_error_response or Response(
            {"detail": "Upstream file could not be retrieved."}, status=502
        )

    content_length_hdr = chosen_resp.headers.get("content-length")

    def stream_chunks():
        bytes_sent = 0
        try:
            for chunk in chosen_resp.iter_bytes(chunk_size=STREAM_CHUNK_SIZE):
                if not chunk:
                    continue
                bytes_sent += len(chunk)
                if bytes_sent > max_bytes:
                    break
                yield chunk
        finally:
            chosen_resp.close()
            chosen_client.close()

    safe_filename = sanitize_filename(chosen_res.filename)
    response = StreamingHttpResponse(stream_chunks(), content_type=chosen_res.mimetype)
    response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    if content_length_hdr and content_length_hdr.isdigit():
        response["Content-Length"] = content_length_hdr
    return response
