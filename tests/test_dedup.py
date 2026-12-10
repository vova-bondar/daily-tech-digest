from datetime import UTC, datetime

import pytest

from digest.dedup import drop_duplicate_urls, drop_similar_titles, normalize_url, title_key
from digest.models import Item


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("http://www.habr.com/ru/articles/1/", "https://habr.com/ru/articles/1"),
        (
            "https://clickhouse.com/blog/post?utm_source=tg&utm_medium=social&id=7#comments",
            "https://clickhouse.com/blog/post?id=7",
        ),
        ("https://example.com/?b=2&a=1&fbclid=xyz", "https://example.com/?a=1&b=2"),
        ("https://arxiv.org/pdf/2612.01234v3", "https://arxiv.org/abs/2612.01234"),
        ("https://arxiv.org/pdf/2612.01234v1.pdf", "https://arxiv.org/abs/2612.01234"),
        ("https://arxiv.org/abs/2612.01234", "https://arxiv.org/abs/2612.01234"),
        (
            "HTTPS://GitHub.com/duckdb/duckdb/releases/tag/v1.5.0",
            "https://github.com/duckdb/duckdb/releases/tag/v1.5.0",
        ),
    ],
)
def test_normalize_url(raw, expected):
    assert normalize_url(raw) == expected


def make_item(source: str, url: str) -> Item:
    return Item(
        source=source,
        title="ClickHouse 26.1",
        url=url,
        published_at=datetime(2026, 12, 8, tzinfo=UTC),
    )


def test_drop_duplicate_urls_keeps_first_and_normalizes():
    items = [
        make_item("ClickHouse Blog", "https://clickhouse.com/blog/26-1?utm_source=rss"),
        make_item("Hacker News", "https://www.clickhouse.com/blog/26-1/"),
        make_item("Хабр", "https://habr.com/ru/articles/2/"),
    ]

    unique = drop_duplicate_urls(items)

    assert [(item.source, item.url) for item in unique] == [
        ("ClickHouse Blog", "https://clickhouse.com/blog/26-1"),
        ("Хабр", "https://habr.com/ru/articles/2"),
    ]


def titled(title: str, source: str = "Хабр") -> Item:
    return Item(
        source=source,
        title=title,
        url=f"https://example.com/{len(title)}",
        published_at=datetime(2026, 12, 10, tzinfo=UTC),
    )


def test_title_key_ignores_case_and_punctuation():
    assert title_key("ClickHouse 26.1: что нового?") == "clickhouse 26 1 что нового"


def test_drop_similar_titles_merges_reposts():
    items = [
        titled("ClickHouse 26.1 released", "ClickHouse Blog"),
        titled("ClickHouse 26.1 Released!", "Hacker News"),
        titled("ClickHouse 26.2 released", "ClickHouse Blog"),
        titled("Как устроен оптимизатор запросов в PostgreSQL"),
    ]

    unique = drop_similar_titles(items)

    assert [item.title for item in unique] == [
        "ClickHouse 26.1 released",
        "ClickHouse 26.2 released",
        "Как устроен оптимизатор запросов в PostgreSQL",
    ]


def test_drop_similar_titles_keeps_different_articles():
    items = [titled("Новый релиз dbt-core"), titled("Почему я ушёл с Airflow")]

    assert drop_similar_titles(items) == items
