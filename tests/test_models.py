from datetime import UTC, datetime

from digest.models import Item


def make_item(**overrides) -> Item:
    fields = {
        "source": "Хабр",
        "title": "ClickHouse в проде",
        "url": "https://habr.com/ru/articles/1/",
        "published_at": datetime(2026, 12, 3, tzinfo=UTC),
    }
    return Item(**(fields | overrides))


def test_text_joins_title_and_summary():
    item = make_item(summary="Как мы переехали с Postgres")

    assert item.text == "ClickHouse в проде\nКак мы переехали с Postgres"


def test_text_without_summary_is_just_title():
    assert make_item().text == "ClickHouse в проде"
