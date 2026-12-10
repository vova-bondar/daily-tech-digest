from datetime import UTC, datetime

import httpx

from digest.models import Item

API_URL = "https://hacker-news.firebaseio.com/v0"
DISCUSSION_URL = "https://news.ycombinator.com/item?id={id}"


class HackerNewsSource:
    def __init__(
        self,
        name: str,
        client: httpx.Client,
        top_limit: int = 60,
        min_points: int = 100,
    ) -> None:
        self.name = name
        self.client = client
        self.top_limit = top_limit
        self.min_points = min_points

    def get_json(self, path: str):
        response = self.client.get(f"{API_URL}/{path}.json")
        response.raise_for_status()
        return response.json()

    def fetch(self, since: datetime) -> list[Item]:
        story_ids = self.get_json("topstories")[: self.top_limit]
        stories = (self.get_json(f"item/{story_id}") for story_id in story_ids)
        return [self.to_item(story) for story in stories if self.is_relevant(story, since)]

    def is_relevant(self, story: dict | None, since: datetime) -> bool:
        return (
            story is not None
            and story.get("type") == "story"
            and story.get("score", 0) >= self.min_points
            and datetime.fromtimestamp(story["time"], tz=UTC) >= since
        )

    def to_item(self, story: dict) -> Item:
        discussion_url = DISCUSSION_URL.format(id=story["id"])
        return Item(
            source=self.name,
            title=story["title"],
            url=story.get("url") or discussion_url,
            published_at=datetime.fromtimestamp(story["time"], tz=UTC),
            summary=f"{story['score']} очков на HN, обсуждение: {discussion_url}",
        )
