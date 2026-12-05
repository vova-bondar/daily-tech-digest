import httpx

from digest.config import Config, SourceConfig
from digest.sources.arxiv import ArxivSource
from digest.sources.base import Source
from digest.sources.habr import HabrSource
from digest.sources.rss import RssSource

__all__ = ["Source", "build_source", "build_sources"]


def build_source(config: SourceConfig, client: httpx.Client) -> Source | None:
    match config.kind:
        case "rss":
            return RssSource(config.name, config.url, client)
        case "arxiv":
            return ArxivSource(config.name, config.categories, client)
        case "habr":
            return HabrSource(config.name, config.hubs, client)
        case _:
            return None


def build_sources(config: Config, client: httpx.Client) -> list[Source]:
    sources = (build_source(source, client) for source in config.enabled_sources)
    return [source for source in sources if source is not None]
