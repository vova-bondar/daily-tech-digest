from datetime import date, timedelta

from digest.config import Topic
from digest.filtering import ScoredItem, score_item
from digest.render import MONTHS
from digest.storage import Storage

WEEK = timedelta(days=6)


def week_title(start: date, end: date) -> str:
    if start.month == end.month:
        period = f"{start.day}–{end.day} {MONTHS[end.month - 1]}"
    else:
        period = f"{start.day} {MONTHS[start.month - 1]} – {end.day} {MONTHS[end.month - 1]}"
    return f"Главное за неделю, {period}"


def top_of_week(
    storage: Storage,
    topics: list[Topic],
    end: date,
    limit: int = 5,
) -> list[ScoredItem]:
    items = storage.delivered_between(end - WEEK, end)
    scored = [score_item(item, topics) for item in items]
    scored.sort(key=lambda entry: (entry.score, entry.item.published_at), reverse=True)
    return scored[:limit]
