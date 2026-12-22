import calendar
import html
import re
from datetime import UTC, datetime

import feedparser
import httpx

from digest import __version__
from digest.models import Item

USER_AGENT = f"daily-tech-digest/{__version__} (+https://github.com/vova-bondar/daily-tech-digest)"
TAG_PATTERN = re.compile(r"<[^>]+>")
SPACES_PATTERN = re.compile(r"\s+")


def clean_html(text: str) -> str:
    without_tags = TAG_PATTERN.sub(" ", text)
    return SPACES_PATTERN.sub(" ", html.unescape(without_tags)).strip()


def entry_published_at(entry: feedparser.FeedParserDict) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed is None:
        return None
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=UTC)


def parse_feed(source_name: str, content: str, since: datetime) -> list[Item]:
    feed = feedparser.parse(content)
    items = []
    for entry in feed.entries:
        published_at = entry_published_at(entry)
        if published_at is None or published_at < since:
            continue
        items.append(
            Item(
                source=source_name,
                title=clean_html(entry.get("title", "")),
                url=entry.get("link", ""),
                published_at=published_at,
                summary=clean_html(entry.get("summary", "")),
                tags=tuple(tag.term for tag in entry.get("tags", []) if tag.get("term")),
            )
        )
    return items


def download(client: httpx.Client, url: str, params: dict | None = None) -> str:
    response = client.get(url, params=params, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    return response.text


class RssSource:
    def __init__(self, name: str, url: str, client: httpx.Client) -> None:
        self.name = name
        self.url = url
        self.client = client

    def fetch(self, since: datetime) -> list[Item]:
        return parse_feed(self.name, download(self.client, self.url), since)
