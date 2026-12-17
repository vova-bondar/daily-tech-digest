import logging
from datetime import datetime

import httpx

from digest.models import Item
from digest.sources.rss import download, parse_feed

log = logging.getLogger(__name__)
HUB_FEED_URL = "https://habr.com/ru/rss/hubs/{hub}/articles/?fl=ru"


class HabrSource:
    def __init__(self, name: str, hubs: list[str], client: httpx.Client) -> None:
        self.name = name
        self.hubs = hubs
        self.client = client

    def fetch(self, since: datetime) -> list[Item]:
        items_by_url: dict[str, Item] = {}
        for hub in self.hubs:
            try:
                content = download(self.client, HUB_FEED_URL.format(hub=hub))
            except httpx.HTTPStatusError as error:
                log.warning("Хаб %s пропущен: %s", hub, error.response.status_code)
                continue
            for item in parse_feed(self.name, content, since):
                items_by_url.setdefault(item.url, item)
        return list(items_by_url.values())
