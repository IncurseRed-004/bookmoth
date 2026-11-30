"""PubMed Central (PMC) open-access biomedical research papers provider."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.cache import cache

from catalog.providers.base import BaseProvider, DownloadResolution, NormalizedResult


class PmcProvider(BaseProvider):
    """PubMed Central Open Access Subset via NCBI E-utilities."""

    slug = "pmc"
    name = "PubMed Central"
    cache_ttl_seconds = 12 * 3600
    allowed_download_domains = ("pmc.ncbi.nlm.nih.gov", "europepmc.org")
    supported_types = ("paper",)

    ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

    def search(self, query: str, filters: dict[str, Any] | None = None) -> list[NormalizedResult]:
        if not query.strip():
            return []

        email = getattr(settings, "BOOKMOTH_CONTACT_EMAIL", "legal@bookmoth.example")
        with self.make_client(timeout=5.0) as client:
            s_resp = client.get(
                self.ESEARCH_URL,
                params={
                    "db": "pmc",
                    "term": f"({query.strip()}) AND open access[filter]",
                    "retmode": "json",
                    "retmax": 8,
                    "tool": "bookmoth",
                    "email": email,
                },
            )
            s_resp.raise_for_status()
            id_list = (s_resp.json().get("esearchresult") or {}).get("idlist") or []
            if not id_list:
                return []

            sum_resp = client.get(
                self.ESUMMARY_URL,
                params={
                    "db": "pmc",
                    "id": ",".join(id_list),
                    "retmode": "json",
                    "tool": "bookmoth",
                    "email": email,
                },
            )
            sum_resp.raise_for_status()
            summary_map = sum_resp.json().get("result") or {}

        results: list[NormalizedResult] = []
        for raw_id in id_list:
            rec = summary_map.get(str(raw_id))
            if not isinstance(rec, dict):
                continue

            pmcid = f"PMC{raw_id}" if not str(raw_id).startswith("PMC") else str(raw_id)
            title = (rec.get("title") or "Untitled").strip().rstrip(".")
            authors = [a.get("name", "").strip() for a in (rec.get("authors") or []) if a.get("name")][:6]
            pubdate = rec.get("pubdate") or ""
            year = int(pubdate[:4]) if len(pubdate) >= 4 and pubdate[:4].isdigit() else None
            journal = rec.get("source") or "PubMed Central"
            pdf_url = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/pdf/"

            item = NormalizedResult(
                id=f"{self.slug}:{pmcid}",
                title=title,
                authors=authors,
                year=year,
                language="en",
                type="paper",
                cover_url=None,
                description=f"Published in {journal}" if journal else None,
                source_name=self.name,
                license_label="PMC Open Access Subset",
                attribution=f"PubMed Central ({pmcid})",
                formats=[{"type": "pdf", "size": None, "url": pdf_url}],
                download_available=True,
                access="direct",
                read_url=f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/",
            )
            cache.set(f"provider_item:{item.id}", item, timeout=self.cache_ttl_seconds)
            results.append(item)

        return results

    def get_item(self, external_id: str) -> NormalizedResult | None:
        return cache.get(f"provider_item:{self.slug}:{external_id}")

    def resolve_download(self, external_id: str, fmt: str | None = None) -> DownloadResolution | None:
        if fmt and fmt.lower().strip() != "pdf":
            return None
        pmcid = external_id if external_id.startswith("PMC") else f"PMC{external_id}"
        return DownloadResolution(
            url=f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/pdf/",
            filename=f"{pmcid}.pdf",
            mimetype="application/pdf",
            expected_size=None,
        )
