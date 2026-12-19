from datetime import UTC, date, datetime

from digest.config import Topic
from digest.models import Item
from digest.storage import Storage
from digest.weekly import top_of_week, week_title

TOPICS = [
    Topic(name="ClickHouse", keywords=["clickhouse"], weight=2.0),
    Topic(name="SQL", keywords=["sql"]),
]


def make_item(number: int, title: str) -> Item:
    return Item(
        source="Хабр",
        title=title,
        url=f"https://habr.com/ru/articles/{number}",
        published_at=datetime(2026, 12, 10 + number, tzinfo=UTC),
    )


def test_week_title_inside_one_month():
    assert week_title(date(2026, 12, 14), date(2026, 12, 20)) == "Главное за неделю, 14–20 декабря"


def test_week_title_across_months():
    assert week_title(date(2026, 12, 28), date(2027, 1, 3)) == (
        "Главное за неделю, 28 декабря – 3 января"
    )


def test_top_of_week_ranks_delivered_items_by_topics():
    old = make_item(1, "ClickHouse и SQL в 2025")
    items = [
        make_item(4, "Заметки про SQL"),
        make_item(5, "ClickHouse и SQL"),
        make_item(6, "Котики"),
    ]
    with Storage() as storage:
        storage.save([old, *items])
        storage.mark_delivered([old], date(2026, 12, 5))
        storage.mark_delivered(items, date(2026, 12, 17))

        top = top_of_week(storage, TOPICS, end=date(2026, 12, 20), limit=2)

    assert [entry.item.title for entry in top] == ["ClickHouse и SQL", "Заметки про SQL"]
