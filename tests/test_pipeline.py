from datetime import UTC, date, datetime

import httpx

from digest.config import Config, Topic
from digest.delivery import DeliveryError
from digest.models import Item
from digest.pipeline import run_digest
from digest.storage import Storage

DAY = date(2026, 12, 15)
SINCE = datetime(2026, 12, 14, tzinfo=UTC)
CONFIG = Config(
    sources=[],
    topics=[Topic(name="ClickHouse", keywords=["clickhouse"]), Topic(name="SQL", keywords=["sql"])],
    min_score=1.0,
    max_items=5,
)


def make_item(title: str, url: str, source: str = "Хабр") -> Item:
    return Item(
        source=source,
        title=title,
        url=url,
        published_at=datetime(2026, 12, 15, 8, tzinfo=UTC),
        summary=f"Подробно про {title}",
    )


class FakeSource:
    def __init__(self, name: str, items: list[Item] | None = None, broken: bool = False) -> None:
        self.name = name
        self.items = items or []
        self.broken = broken

    def fetch(self, since: datetime) -> list[Item]:
        if self.broken:
            raise httpx.ConnectError("нет сети")
        return self.items


class FakeTelegram:
    def __init__(self, broken: bool = False) -> None:
        self.messages: list[str] = []
        self.broken = broken

    def send(self, messages: list[str]) -> None:
        if self.broken:
            raise DeliveryError("Боту ещё никто не написал")
        self.messages.extend(messages)


SOURCES = [
    FakeSource(
        "Хабр",
        [
            make_item("Проекции в ClickHouse", "https://habr.com/ru/articles/1/"),
            make_item("Рецепт борща", "https://habr.com/ru/articles/2/"),
        ],
    ),
    FakeSource(
        "Hacker News",
        [make_item("Проекции в ClickHouse", "https://habr.com/ru/articles/1?utm_source=hn")],
    ),
    FakeSource("Блог", broken=True),
]


def test_run_digest_end_to_end(tmp_path):
    telegram = FakeTelegram()
    with Storage() as storage:
        result = run_digest(CONFIG, SOURCES, storage, SINCE, DAY, tmp_path, telegram=telegram)

        assert result.collected == 3
        assert result.fresh == 2
        assert [entry.item.title for entry in result.selected] == ["Проекции в ClickHouse"]
        assert result.failed_sources == ["Блог"]
        assert result.digest_path == tmp_path / "2026-12-15.md"
        digest_text = result.digest_path.read_text(encoding="utf-8")
        assert "Проекции в ClickHouse" in digest_text
        assert "Просмотрено 3, новых 2, в выпуске 1. Не ответили: Блог" in digest_text
        assert "Проекции в ClickHouse" in telegram.messages[0]
        assert len(storage.delivered_between(DAY, DAY)) == 1


def test_second_run_skips_already_seen_items(tmp_path):
    with Storage() as storage:
        run_digest(CONFIG, SOURCES, storage, SINCE, DAY, tmp_path)
        result = run_digest(CONFIG, SOURCES, storage, SINCE, DAY, tmp_path)

    assert result.fresh == 0
    assert result.selected == []


def test_dry_run_prints_and_saves_nothing(tmp_path, capsys):
    with Storage() as storage:
        result = run_digest(CONFIG, SOURCES, storage, SINCE, DAY, tmp_path, dry_run=True)

        assert result.digest_path is None
        assert storage.known_urls() == set()
    assert "# Дайджест за 15 декабря 2026" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_telegram_failure_does_not_lose_digest(tmp_path):
    with Storage() as storage:
        result = run_digest(
            CONFIG, SOURCES, storage, SINCE, DAY, tmp_path, telegram=FakeTelegram(broken=True)
        )

        assert result.digest_path is not None
        assert result.sent_to_telegram is False
        assert len(storage.delivered_between(DAY, DAY)) == 1
