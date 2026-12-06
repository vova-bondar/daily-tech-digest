import re
from datetime import datetime

import httpx

from digest.models import Item
from digest.sources.rss import download, parse_feed

API_URL = "https://export.arxiv.org/api/query"
VERSION_SUFFIX = re.compile(r"v\d+$")


def build_query(categories: list[str]) -> str:
    return " OR ".join(f"cat:{category}" for category in categories)


def canonical_abs_url(url: str) -> str:
    return VERSION_SUFFIX.sub("", url.replace("http://", "https://"))


class ArxivSource:
    def __init__(
        self,
        name: str,
        categories: list[str],
        client: httpx.Client,
        max_results: int = 200,
    ) -> None:
        self.name = name
        self.categories = categories
        self.client = client
        self.max_results = max_results

    def fetch(self, since: datetime) -> list[Item]:
        params = {
            "search_query": build_query(self.categories),
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": self.max_results,
        }
        items = parse_feed(self.name, download(self.client, API_URL, params), since)
        return [
            Item(
                source=item.source,
                title=item.title,
                url=canonical_abs_url(item.url),
                published_at=item.published_at,
                summary=item.summary,
                tags=item.tags,
            )
            for item in items
        ]
