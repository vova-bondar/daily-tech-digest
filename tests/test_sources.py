from datetime import UTC, datetime
from pathlib import Path

import httpx

from digest.config import Config, SourceConfig, Topic
from digest.sources import build_sources
from digest.sources.arxiv import API_URL, ArxivSource, build_query, canonical_abs_url
from digest.sources.github_releases import GitHubReleasesSource
from digest.sources.habr import HabrSource
from digest.sources.hackernews import HackerNewsSource
from digest.sources.rss import RssSource, clean_html, parse_feed

FIXTURES = Path(__file__).parent / "fixtures"
SINCE = datetime(2026, 12, 3, tzinfo=UTC)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def client_returning(body: str, requests: list[httpx.Request] | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        return httpx.Response(200, text=body)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_clean_html_strips_tags_and_entities():
    assert clean_html("<p>Про <b>проекции</b>&nbsp;и\n представления</p>") == (
        "Про проекции и представления"
    )


def test_parse_feed_keeps_only_fresh_dated_entries():
    items = parse_feed("Хабр", fixture("habr.xml"), SINCE)

    assert len(items) == 1
    item = items[0]
    assert item.title == "Как мы ускорили запросы в ClickHouse в 10 раз"
    assert item.url == "https://habr.com/ru/articles/900001/"
    assert item.published_at == datetime(2026, 12, 3, 15, 30, tzinfo=UTC)
    assert item.summary == "Рассказываем про проекции и материализованные представления."
    assert item.tags == ("ClickHouse", "Базы данных")


def test_rss_source_downloads_feed():
    source = RssSource("Хабр", "https://habr.com/ru/rss/", client_returning(fixture("habr.xml")))

    assert [item.source for item in source.fetch(SINCE)] == ["Хабр"]


def test_build_query_joins_categories():
    assert build_query(["cs.AI", "cs.DB"]) == "cat:cs.AI OR cat:cs.DB"


def test_canonical_abs_url_drops_version_and_uses_https():
    assert canonical_abs_url("http://arxiv.org/abs/2612.01234v2") == (
        "https://arxiv.org/abs/2612.01234"
    )


def test_arxiv_source_parses_entries_and_sends_query():
    requests: list[httpx.Request] = []
    client = client_returning(fixture("arxiv.xml"), requests)

    items = ArxivSource("arXiv", ["cs.AI", "cs.LO"], client).fetch(SINCE)

    assert len(items) == 1
    assert items[0].title == "Formal Theorem Proving with Large Language Models"
    assert items[0].url == "https://arxiv.org/abs/2612.01234"
    assert items[0].summary == "We study how LLMs can produce Lean proofs."
    assert items[0].tags == ("cs.AI", "cs.LO")
    assert str(requests[0].url).startswith(API_URL)
    assert requests[0].url.params["search_query"] == "cat:cs.AI OR cat:cs.LO"


def test_habr_source_reads_every_hub_and_drops_repeats():
    requests: list[httpx.Request] = []
    client = client_returning(fixture("habr.xml"), requests)

    items = HabrSource("Хабр", ["clickhouse", "bigdata"], client).fetch(SINCE)

    assert [request.url.path for request in requests] == [
        "/ru/rss/hubs/clickhouse/articles/",
        "/ru/rss/hubs/bigdata/articles/",
    ]
    assert len(items) == 1


def test_build_sources_creates_known_kinds_from_config():
    config = Config(
        sources=[
            SourceConfig(name="Блог", kind="rss", url="https://example.com/feed"),
            SourceConfig(name="arXiv", kind="arxiv", categories=["cs.DB"]),
            SourceConfig(name="Хабр", kind="habr", hubs=["python"]),
            SourceConfig(name="GitHub", kind="github_releases", repos=["duckdb/duckdb"]),
            SourceConfig(name="HN", kind="hackernews"),
            SourceConfig(name="Выключен", kind="rss", url="https://x.org/feed", enabled=False),
        ],
        topics=[Topic(name="SQL", keywords=["sql"])],
    )

    sources = build_sources(config, client_returning(""))

    assert [type(source) for source in sources] == [
        RssSource,
        ArxivSource,
        HabrSource,
        GitHubReleasesSource,
        HackerNewsSource,
    ]


def test_habr_source_skips_missing_hub():
    def handler(request: httpx.Request) -> httpx.Response:
        if "/hubs/gone/" in request.url.path:
            return httpx.Response(404)
        return httpx.Response(200, text=fixture("habr.xml"))

    client = httpx.Client(transport=httpx.MockTransport(handler))

    items = HabrSource("Хабр", ["gone", "python"], client).fetch(SINCE)

    assert len(items) == 1
