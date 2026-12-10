from datetime import UTC, date, datetime

import pytest

from digest.models import Item
from digest.storage import Storage


def make_item(number: int, **overrides) -> Item:
    fields = {
        "source": "Хабр",
        "title": f"Статья {number}",
        "url": f"https://habr.com/ru/articles/{number}/",
        "published_at": datetime(2026, 12, 8, number, tzinfo=UTC),
        "summary": "Про ClickHouse",
        "tags": ("ClickHouse", "SQL"),
    }
    return Item(**(fields | overrides))


@pytest.fixture
def storage():
    with Storage() as storage:
        yield storage


def test_save_skips_already_known_urls(storage):
    assert storage.save([make_item(1), make_item(2)]) == 2
    assert storage.save([make_item(2), make_item(3)]) == 1
    assert storage.known_urls() == {make_item(n).url for n in (1, 2, 3)}


def test_only_new_filters_out_saved_items(storage):
    storage.save([make_item(1)])

    assert storage.only_new([make_item(1), make_item(2)]) == [make_item(2)]


def test_delivered_items_are_read_back_unchanged(storage):
    items = [make_item(1), make_item(2)]
    storage.save(items)
    storage.mark_delivered(items, date(2026, 12, 8))
    storage.mark_delivered(items[:1], date(2026, 12, 9))

    week = storage.delivered_between(date(2026, 12, 7), date(2026, 12, 13))

    assert week == [make_item(2), make_item(1)]


def test_delivered_between_respects_dates(storage):
    storage.save([make_item(1)])
    storage.mark_delivered([make_item(1)], date(2026, 12, 1))

    assert storage.delivered_between(date(2026, 12, 7), date(2026, 12, 13)) == []


def test_storage_persists_to_file(tmp_path):
    path = tmp_path / "history.sqlite"
    with Storage(path) as storage:
        storage.save([make_item(1)])

    with Storage(path) as storage:
        assert storage.known_urls() == {make_item(1).url}
