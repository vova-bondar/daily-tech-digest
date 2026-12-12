import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache

from digest.config import Topic
from digest.models import Item

SHORT_KEYWORD_LENGTH = 3


@dataclass(frozen=True, slots=True)
class ScoredItem:
    item: Item
    score: float
    topics: tuple[str, ...]
    rating: int | None = None


@cache
def keyword_pattern(keyword: str) -> re.Pattern[str]:
    ending = r"(?!\w)" if len(keyword) <= SHORT_KEYWORD_LENGTH else ""
    return re.compile(rf"(?<!\w){re.escape(keyword)}{ending}")


def mentions(text: str, keyword: str) -> bool:
    return keyword_pattern(keyword).search(text) is not None


def score_item(item: Item, topics: Iterable[Topic]) -> ScoredItem:
    text = " ".join((item.title, item.summary, *item.tags)).lower()
    matched = [
        topic for topic in topics if any(mentions(text, keyword) for keyword in topic.keywords)
    ]
    return ScoredItem(
        item=item,
        score=sum(topic.weight for topic in matched),
        topics=tuple(topic.name for topic in matched),
    )


def select_relevant(
    items: Iterable[Item],
    topics: list[Topic],
    min_score: float,
    max_items: int,
) -> list[ScoredItem]:
    scored = (score_item(item, topics) for item in items)
    relevant = [entry for entry in scored if entry.score >= min_score]
    relevant.sort(key=lambda entry: (entry.score, entry.item.published_at), reverse=True)
    return relevant[:max_items]
