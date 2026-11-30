"""Provider registry for all Bookmoth legal catalog sources."""

from catalog.providers.arxiv import ArxivProvider
from catalog.providers.base import BaseProvider
from catalog.providers.curated import CuratedProvider
from catalog.providers.doab import DoabOpenBooksProvider
from catalog.providers.doaj import DoajProvider
from catalog.providers.gutendex import GutendexProvider
from catalog.providers.internet_archive import InternetArchiveProvider
from catalog.providers.manga import MangaManhwaProvider
from catalog.providers.openlibrary import OpenLibraryProvider
from catalog.providers.pmc import PmcProvider
from catalog.providers.standard_ebooks import StandardEbooksProvider
from catalog.providers.webnovels import WebNovelLinksProvider
from catalog.providers.wikisource import WikisourceProvider

PROVIDER_REGISTRY: dict[str, BaseProvider] = {
    "standard_ebooks": StandardEbooksProvider(),
    "gutendex": GutendexProvider(),
    "curated": CuratedProvider(),
    "internet_archive": InternetArchiveProvider(),
    "openlibrary": OpenLibraryProvider(),
    "wikisource": WikisourceProvider(),
    "doab": DoabOpenBooksProvider(),
    "arxiv": ArxivProvider(),
    "pmc": PmcProvider(),
    "doaj": DoajProvider(),
    "manga_manhwa": MangaManhwaProvider(),
    "webnovels": WebNovelLinksProvider(),
}
