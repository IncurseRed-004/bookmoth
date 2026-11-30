"""Unit tests for all Bookmoth catalog providers using mocked HTTP responses."""

from unittest.mock import MagicMock, patch
import pytest

from catalog.models import CuratedResource
from catalog.providers.arxiv import ArxivProvider
from catalog.providers.crossref import CrossrefProvider
from catalog.providers.curated import CuratedProvider
from catalog.providers.doab import DoabOpenBooksProvider
from catalog.providers.doaj import DoajProvider
from catalog.providers.gutendex import GutendexProvider
from catalog.providers.internet_archive import InternetArchiveProvider
from catalog.providers.manga import MangaManhwaProvider
from catalog.providers.open_textbooks import OpenTextbookLibraryProvider
from catalog.providers.openlibrary import OpenLibraryProvider
from catalog.providers.pmc import PmcProvider
from catalog.providers.standard_ebooks import StandardEbooksProvider
from catalog.providers.webnovels import WebNovelLinksProvider
from catalog.providers.wikimedia_commons import WikimediaCommonsProvider
from catalog.providers.wikisource import WikisourceProvider


def _mock_response(status_code=200, json_data=None, text_data=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data or {}
    resp.text = text_data
    resp.raise_for_status = MagicMock()
    return resp


def test_gutendex_search_and_resolve(monkeypatch):
    payload = {
        "results": [
            {
                "id": 1342,
                "title": "Pride and Prejudice",
                "authors": [{"name": "Austen, Jane"}],
                "languages": ["en"],
                "copyright": False,
                "subjects": ["Courtship -- Fiction"],
                "formats": {
                    "application/epub+zip": "https://www.gutenberg.org/ebooks/1342.epub3.images",
                    "text/plain; charset=utf-8": "https://www.gutenberg.org/ebooks/1342.txt.utf-8",
                    "image/jpeg": "https://www.gutenberg.org/cache/epub/1342/pg1342.cover.medium.jpg",
                },
            }
        ]
    }
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = _mock_response(200, json_data=payload)

    provider = GutendexProvider()
    monkeypatch.setattr(provider, "make_client", lambda **kw: mock_client)

    results = provider.search("pride and prejudice")
    assert len(results) == 1
    assert results[0].id == "gutendex:1342"
    assert results[0].download_available is True
    assert results[0].license_label == "Public Domain"
    assert [f["type"] for f in results[0].formats] == ["epub", "txt"]

    res = provider.resolve_download("1342", "epub")
    assert res is not None
    assert res.filename == "Pride_and_Prejudice.epub"
    assert res.mimetype == "application/epub+zip"


def test_openlibrary_borrowable_never_direct(monkeypatch):
    payload = {
        "docs": [
            {
                "key": "/works/OL123W",
                "title": "Sample Borrowable Book",
                "author_name": ["Author One"],
                "first_publish_year": 1995,
                "language": ["eng"],
                "cover_i": 555,
                "ebook_access": "borrowable",
                "public_scan_b": False,
            }
        ]
    }
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = _mock_response(200, json_data=payload)

    provider = OpenLibraryProvider()
    monkeypatch.setattr(provider, "make_client", lambda **kw: mock_client)

    results = provider.search("sample")
    assert len(results) == 1
    assert results[0].access == "borrow_only"
    assert results[0].download_available is False
    assert provider.resolve_download("OL123W") is None


def test_internet_archive_blocks_lending_and_encrypted_files(monkeypatch):
    search_payload = {
        "response": {
            "docs": [
                {
                    "identifier": "open-pd-item",
                    "title": "Open PD Book",
                    "creator": ["Jane Doe"],
                    "year": "1920",
                    "format": ["EPUB", "Text PDF"],
                    "licenseurl": "https://creativecommons.org/publicdomain/mark/1.0/",
                    "collection": ["opensource"],
                },
                {
                    "identifier": "lending-item",
                    "title": "Restricted Lending Book",
                    "creator": ["John Doe"],
                    "year": "2015",
                    "format": ["Lending PDF"],
                    "collection": ["inlibrary", "internetarchivebooks"],
                },
            ]
        }
    }
    meta_payload = {
        "metadata": {
            "licenseurl": "https://creativecommons.org/publicdomain/mark/1.0/",
            "collection": ["opensource"],
            "access-restricted-item": "false",
        },
        "files": [
            {"name": "secret_encrypted.pdf", "size": "1000"},
            {"name": "open_pd_book.epub", "size": "2048"},
        ],
    }

    provider = InternetArchiveProvider()
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.side_effect = [
        _mock_response(200, json_data=search_payload),
        _mock_response(200, json_data=meta_payload),
    ]
    monkeypatch.setattr(provider, "make_client", lambda **kw: mock_client)

    results = provider.search("open pd")
    assert len(results) == 2
    assert results[0].download_available is True
    assert results[0].access == "direct"
    assert results[1].download_available is False
    assert results[1].access == "borrow_only"

    dl = provider.resolve_download("open-pd-item", "epub")
    assert dl is not None
    assert "encrypted" not in dl.filename
    assert dl.filename == "open_pd_book.epub"


def test_arxiv_parses_atom_xml(monkeypatch):
    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/1706.03762v7</id>
        <published>2017-06-12T17:57:34Z</published>
        <title>Attention Is All You Need</title>
        <summary>Transformer architecture paper.</summary>
        <author><name>Ashish Vaswani</name></author>
      </entry>
    </feed>"""

    provider = ArxivProvider()
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = _mock_response(200, text_data=atom_xml)
    monkeypatch.setattr(provider, "make_client", lambda **kw: mock_client)

    with patch("catalog.providers.arxiv._respect_arxiv_rate_limit"):
        results = provider.search("attention is all you need")

    assert len(results) == 1
    assert results[0].id == "arxiv:1706.03762"
    assert results[0].year == 2017
    assert results[0].type == "paper"
    dl = provider.resolve_download("1706.03762", "pdf")
    assert dl is not None and dl.url == "https://arxiv.org/pdf/1706.03762"


def test_standard_ebooks_appends_source_download(monkeypatch):
    search_html = '<a href="/ebooks/jane-austen/pride-and-prejudice">Pride</a>'
    book_html = """
    <html><head>
      <meta property="og:image" content="https://standardebooks.org/images/covers/test.jpg" />
      <meta name="description" content="Classic novel." />
    </head><body>
      <h1>Pride and Prejudice</h1>
      <p class="author">Jane Austen</p>
      <a href="/ebooks/jane-austen/pride-and-prejudice/downloads/pride.epub">EPUB</a>
      <a href="/ebooks/jane-austen/pride-and-prejudice/downloads/pride.azw3">AZW3</a>
    </body></html>"""

    provider = StandardEbooksProvider()
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.side_effect = [
        _mock_response(200, text_data=search_html),
        _mock_response(200, text_data=book_html),
    ]
    monkeypatch.setattr(provider, "make_client", lambda **kw: mock_client)

    results = provider.search("pride")
    assert len(results) == 1
    assert results[0].download_available is True

    dl = provider.resolve_download("ebooks/jane-austen/pride-and-prejudice", "epub")
    assert dl is not None
    assert dl.url.endswith("?source=download")


@pytest.mark.django_db
def test_curated_provider_openstax_and_comics():
    CuratedResource.objects.create(
        slug_id="openstax:calc-test",
        title="Calculus Volume 1",
        authors=["Gilbert Strang"],
        subject="Mathematics",
        year=2016,
        type="textbook",
        source_slug="openstax",
        source_name="OpenStax",
        license_label="CC BY-NC-SA 4.0",
        pdf_url="https://assets.openstax.org/oscms-prodcms/media/documents/calculus-volume-1_-_WEB.pdf",
        read_url="https://openstax.org/details/books/calculus-volume-1",
        access="direct",
        badge="Best for textbooks (PDF)",
    )
    CuratedResource.objects.create(
        slug_id="dcm:test-comic",
        title="Golden Age Superman Archive",
        type="comic",
        source_slug="digital_comic_museum",
        source_name="Digital Comic Museum",
        license_label="Public Domain (Free account required)",
        read_url="https://digitalcomicmuseum.com/",
        access="account_required",
        badge="Free account required",
    )

    provider = CuratedProvider()
    tb_results = provider.search("calculus", {"type": "textbook"})
    assert len(tb_results) == 1
    assert tb_results[0].badge == "Best for textbooks (PDF)"
    assert provider.resolve_download("openstax:calc-test", "pdf") is not None

    comic_results = provider.search("superman", {"type": "comic"})
    assert len(comic_results) == 1
    assert comic_results[0].access == "account_required"
    assert comic_results[0].download_available is False
    assert provider.resolve_download("dcm:test-comic") is None


def test_pmc_doaj_doab_and_webnovels(monkeypatch):
    # PMC
    pmc = PmcProvider()
    pmc_client = MagicMock()
    pmc_client.__enter__.return_value = pmc_client
    pmc_client.get.side_effect = [
        _mock_response(200, json_data={"esearchresult": {"idlist": ["999999"]}}),
        _mock_response(
            200,
            json_data={"result": {"999999": {"title": "Biomed OA Paper", "authors": [{"name": "A. Smith"}], "pubdate": "2024 Jan"}}},
        ),
    ]
    monkeypatch.setattr(pmc, "make_client", lambda **kw: pmc_client)
    pmc_res = pmc.search("biomed")
    assert len(pmc_res) == 1 and pmc_res[0].download_available is True

    # DOAJ
    doaj = DoajProvider()
    doaj_client = MagicMock()
    doaj_client.__enter__.return_value = doaj_client
    doaj_client.get.return_value = _mock_response(
        200,
        json_data={
            "results": [
                {
                    "id": "art1",
                    "bibjson": {
                        "title": "Open Journal Paper",
                        "year": "2023",
                        "author": [{"name": "B. Jones"}],
                        "link": [{"type": "fulltext", "url": "https://example.org/paper.pdf"}],
                        "journal": {"title": "Open Sci", "license": [{"type": "CC BY"}]},
                    },
                }
            ]
        },
    )
    monkeypatch.setattr(doaj, "make_client", lambda **kw: doaj_client)
    doaj_res = doaj.search("open journal")
    assert len(doaj_res) == 1 and doaj_res[0].access == "read_online"

    # DOAB / OpenAlex
    doab = DoabOpenBooksProvider()
    doab_client = MagicMock()
    doab_client.__enter__.return_value = doab_client
    doab_client.get.return_value = _mock_response(
        200,
        json_data={
            "results": [
                {
                    "id": "https://openalex.org/W123",
                    "title": "Open Monograph",
                    "publication_year": 2022,
                    "language": "en",
                    "authorships": [{"author": {"display_name": "C. Lee"}}],
                    "best_oa_location": {"pdf_url": "https://repo.edu/book.pdf", "license": "cc-by"},
                }
            ]
        },
    )
    monkeypatch.setattr(doab, "make_client", lambda **kw: doab_client)
    doab_res = doab.search("monograph")
    assert len(doab_res) == 1 and doab_res[0].type == "book"
    doab_tb = doab.search("monograph", {"type": "textbook"})
    assert len(doab_tb) == 1 and doab_tb[0].type == "textbook"

    # Web novels are strictly outbound-only and only appear on type=webnovel
    wn = WebNovelLinksProvider()
    assert wn.search("shadow", {"type": "book"}) == []
    wn_res = wn.search("shadow", {"type": "webnovel"})
    assert len(wn_res) == 4
    assert all(r.download_available is False and r.access == "read_online" for r in wn_res)


def test_manga_manhwa_and_wikisource(monkeypatch):
    # Manga / Manhwa via AniList + official publisher links
    mm = MangaManhwaProvider()
    mm_client = MagicMock()
    mm_client.__enter__.return_value = mm_client
    mm_client.post.return_value = _mock_response(
        200,
        json_data={
            "data": {
                "Page": {
                    "media": [
                        {
                            "id": 105398,
                            "countryOfOrigin": "KR",
                            "title": {"english": "Solo Leveling", "romaji": "Na Honjaman Level Up"},
                            "startDate": {"year": 2018},
                            "coverImage": {"large": "https://img.example/sl.jpg"},
                            "description": "Action manhwa.",
                            "staff": {"nodes": [{"name": {"full": "Chugong"}}]},
                            "externalLinks": [
                                {"site": "Tappytoon", "url": "https://www.tappytoon.com/en/book/solo-leveling-official"},
                                {"site": "Unofficial", "url": "https://pirate.example/sl"},
                            ],
                        }
                    ]
                }
            }
        },
    )
    monkeypatch.setattr(mm, "make_client", lambda **kw: mm_client)
    kr_res = mm.search("solo leveling", {"type": "manhwa"})
    assert len(kr_res) == 1
    assert kr_res[0].type == "manhwa"
    assert kr_res[0].source_name == "Tappytoon"
    assert kr_res[0].read_url == "https://www.tappytoon.com/en/book/solo-leveling-official"
    assert kr_res[0].download_available is False

    # Wikisource
    ws = WikisourceProvider()
    ws_client = MagicMock()
    ws_client.__enter__.return_value = ws_client
    ws_client.get.return_value = _mock_response(
        200,
        json_data={"query": {"search": [{"pageid": 42, "title": "The Art of War", "snippet": "Sun Tzu"}]}},
    )
    monkeypatch.setattr(ws, "make_client", lambda **kw: ws_client)
    ws_res = ws.search("art of war")
    assert len(ws_res) == 1 and ws_res[0].source_name == "Wikisource"


def test_open_textbooks_wikimedia_commons_and_crossref(monkeypatch):
    # Open Textbook Library
    otl = OpenTextbookLibraryProvider()
    otl_client = MagicMock()
    otl_client.__enter__.return_value = otl_client
    otl_client.get.return_value = _mock_response(
        200,
        json_data={
            "data": [
                {
                    "id": 99,
                    "title": "Whitman Calculus",
                    "copyright_year": 2018,
                    "language": "eng",
                    "license": "CC BY-NC-SA",
                    "contributors": [{"first_name": "David", "last_name": "Guichard"}],
                    "formats": [{"type": "PDF", "url": "https://example.edu/calc.pdf"}],
                    "url": "https://open.umn.edu/opentextbooks/textbooks/whitman-calculus",
                }
            ]
        },
    )
    monkeypatch.setattr(otl, "make_client", lambda **kw: otl_client)
    otl_res = otl.search("calculus")
    assert len(otl_res) == 1 and otl_res[0].source_name == "Open Textbook Library"

    # Wikimedia Commons PDFs (direct download supported)
    wc = WikimediaCommonsProvider()
    wc_client = MagicMock()
    wc_client.__enter__.return_value = wc_client
    wc_client.get.return_value = _mock_response(
        200,
        json_data={
            "query": {
                "pages": {
                    "777": {
                        "title": "File:Pride_and_Prejudice_1813.pdf",
                        "imageinfo": [
                            {
                                "url": "https://upload.wikimedia.org/wikipedia/commons/6/65/Pride.pdf?utm_source=x",
                                "mime": "application/pdf",
                                "size": 102400,
                            }
                        ],
                    }
                }
            }
        },
    )
    monkeypatch.setattr(wc, "make_client", lambda **kw: wc_client)
    wc_res = wc.search("pride")
    assert len(wc_res) == 1 and wc_res[0].download_available is True
    dl = wc.resolve_download("777", "pdf")
    assert dl is not None and dl.url == "https://upload.wikimedia.org/wikipedia/commons/6/65/Pride.pdf"

    # Crossref
    cr = CrossrefProvider()
    cr_client = MagicMock()
    cr_client.__enter__.return_value = cr_client
    cr_client.get.return_value = _mock_response(
        200,
        json_data={
            "message": {
                "items": [
                    {
                        "DOI": "10.1000/test-book",
                        "title": ["Linear Algebra Done Right"],
                        "type": "book",
                        "author": [{"given": "Sheldon", "family": "Axler"}],
                        "published": {"date-parts": [[2024]]},
                        "publisher": "Springer",
                    }
                ]
            }
        },
    )
    monkeypatch.setattr(cr, "make_client", lambda **kw: cr_client)
    cr_res = cr.search("linear algebra", {"type": "book"})
    assert len(cr_res) == 1 and cr_res[0].source_name == "Crossref" and cr_res[0].type == "book"
