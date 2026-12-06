import httpx

from digest.config import Config, SourceConfig
from digest.sources.arxiv import ArxivSource
from digest.sources.base import Source
from digest.sources.github_releases import GitHubReleasesSource
from digest.sources.habr import HabrSource
from digest.sources.hackernews import HackerNewsSource
from digest.sources.rss import RssSource

__all__ = ["Source", "build_source", "build_sources"]


def build_source(config: SourceConfig, client: httpx.Client) -> Source:
    match config.kind:
        case "rss":
            return RssSource(config.name, config.url, client)
        case "arxiv":
            return ArxivSource(config.name, config.categories, client)
        case "habr":
            return HabrSource(config.name, config.hubs, client)
        case "github_releases":
            return GitHubReleasesSource(config.name, config.repos, client)
        case "hackernews":
            return HackerNewsSource(config.name, client)


def build_sources(config: Config, client: httpx.Client) -> list[Source]:
    return [build_source(source, client) for source in config.enabled_sources]
