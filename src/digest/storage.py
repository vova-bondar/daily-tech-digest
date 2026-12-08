import json
import sqlite3
from collections.abc import Iterable
from datetime import UTC, date, datetime
from pathlib import Path

from digest.models import Item

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    url TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    published_at TEXT NOT NULL,
    summary TEXT NOT NULL,
    tags TEXT NOT NULL,
    first_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deliveries (
    url TEXT NOT NULL REFERENCES items (url),
    delivered_on TEXT NOT NULL,
    PRIMARY KEY (url, delivered_on)
);
"""


def item_from_row(row: sqlite3.Row) -> Item:
    return Item(
        source=row["source"],
        title=row["title"],
        url=row["url"],
        published_at=datetime.fromisoformat(row["published_at"]),
        summary=row["summary"],
        tags=tuple(json.loads(row["tags"])),
    )


class Storage:
    def __init__(self, path: Path | str = ":memory:") -> None:
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def close(self) -> None:
        self.connection.close()

    def known_urls(self) -> set[str]:
        return {row["url"] for row in self.connection.execute("SELECT url FROM items")}

    def only_new(self, items: Iterable[Item]) -> list[Item]:
        known = self.known_urls()
        return [item for item in items if item.url not in known]

    def save(self, items: Iterable[Item]) -> int:
        now = datetime.now(UTC).isoformat()
        rows = [
            (
                item.url,
                item.source,
                item.title,
                item.published_at.isoformat(),
                item.summary,
                json.dumps(item.tags, ensure_ascii=False),
                now,
            )
            for item in items
        ]
        with self.connection:
            cursor = self.connection.executemany(
                "INSERT OR IGNORE INTO items VALUES (?, ?, ?, ?, ?, ?, ?)", rows
            )
        return cursor.rowcount

    def mark_delivered(self, items: Iterable[Item], day: date) -> None:
        rows = [(item.url, day.isoformat()) for item in items]
        with self.connection:
            self.connection.executemany("INSERT OR IGNORE INTO deliveries VALUES (?, ?)", rows)

    def delivered_between(self, start: date, end: date) -> list[Item]:
        rows = self.connection.execute(
            """
            SELECT DISTINCT items.*
            FROM items
            JOIN deliveries USING (url)
            WHERE delivered_on BETWEEN ? AND ?
            ORDER BY published_at DESC
            """,
            (start.isoformat(), end.isoformat()),
        )
        return [item_from_row(row) for row in rows]
