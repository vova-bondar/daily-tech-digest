from datetime import UTC, datetime

import httpx

from digest.sources.github_releases import GitHubReleasesSource, first_paragraph
from digest.sources.hackernews import HackerNewsSource

SINCE = datetime(2026, 12, 5, tzinfo=UTC)
FRESH = int(datetime(2026, 12, 6, 9, tzinfo=UTC).timestamp())
STALE = int(datetime(2026, 11, 1, tzinfo=UTC).timestamp())


def json_client(routes: dict[str, object]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=routes[request.url.path])

    return httpx.Client(transport=httpx.MockTransport(handler))


def release(tag: str, published_at: str, **overrides) -> dict:
    return {
        "tag_name": tag,
        "name": f"Release {tag}",
        "html_url": f"https://github.com/duckdb/duckdb/releases/tag/{tag}",
        "published_at": published_at,
        "body": "Faster joins.\n\nFull changelog below.",
        "draft": False,
        "prerelease": False,
    } | overrides


def test_first_paragraph_cuts_changelog():
    assert first_paragraph("Faster joins.\n\nFull changelog below.") == "Faster joins."
    assert first_paragraph(None) == ""


def test_github_releases_skip_old_drafts_and_prereleases():
    client = json_client(
        {
            "/repos/duckdb/duckdb/releases": [
                release("v1.5.0", "2026-12-05T12:00:00Z"),
                release("v1.5.1-rc", "2026-12-05T13:00:00Z", prerelease=True),
                release("v1.6.0", "2026-12-05T14:00:00Z", draft=True),
                release("v1.4.0", "2026-10-01T12:00:00Z"),
            ]
        }
    )

    items = GitHubReleasesSource("GitHub", ["duckdb/duckdb"], client).fetch(SINCE)

    assert [item.title for item in items] == ["duckdb/duckdb: Release v1.5.0"]
    assert items[0].summary == "Faster joins."
    assert items[0].tags == ("release", "duckdb")


def test_hackernews_keeps_fresh_popular_stories():
    client = json_client(
        {
            "/v0/topstories.json": [1, 2, 3, 4],
            "/v0/item/1.json": {
                "id": 1,
                "type": "story",
                "title": "ClickHouse 26.1 released",
                "url": "https://clickhouse.com/blog/26-1",
                "score": 320,
                "time": FRESH,
            },
            "/v0/item/2.json": {
                "id": 2,
                "type": "story",
                "title": "Ask HN",
                "score": 150,
                "time": FRESH,
            },
            "/v0/item/3.json": {
                "id": 3,
                "type": "story",
                "title": "Тихая",
                "score": 5,
                "time": FRESH,
            },
            "/v0/item/4.json": {
                "id": 4,
                "type": "story",
                "title": "Старая",
                "score": 900,
                "time": STALE,
            },
        }
    )

    items = HackerNewsSource("Hacker News", client).fetch(SINCE)

    assert [item.url for item in items] == [
        "https://clickhouse.com/blog/26-1",
        "https://news.ycombinator.com/item?id=2",
    ]
    assert items[0].summary.startswith("320 очков на HN")
