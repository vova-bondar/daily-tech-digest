import json
import logging
import re
from collections.abc import Sequence
from dataclasses import replace

from digest.config import Topic
from digest.filtering import ScoredItem
from digest.llm import LlmClient, LlmError

log = logging.getLogger(__name__)
JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)

SYSTEM_PROMPT = """\
Ты помогаешь собрать дайджест для дата-инженера. Его темы: {topics}.
Оцени каждую статью числом от 0 до 10: насколько ему стоит её прочитать.
10: важная новость или сильная статья прямо по теме, 5: по теме, но проходная,
0: не по теме или реклама. Ответь только JSON вида {{"ratings": [{{"id": 1, "rating": 7}}]}}.
"""


def build_request(entries: Sequence[ScoredItem]) -> str:
    return "\n\n".join(
        f"[{number}] {entry.item.title}\n{entry.item.summary[:600]}"
        for number, entry in enumerate(entries, start=1)
    )


def parse_ratings(answer: str) -> dict[int, int]:
    match = JSON_BLOCK.search(answer)
    if match is None:
        return {}
    try:
        entries = json.loads(match.group())["ratings"]
        return {int(entry["id"]): max(0, min(10, int(entry["rating"]))) for entry in entries}
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return {}


def rerank(
    entries: Sequence[ScoredItem],
    topics: Sequence[Topic],
    llm: LlmClient | None,
    max_items: int,
    min_rating: int = 5,
) -> list[ScoredItem]:
    if llm is None or not entries:
        return list(entries[:max_items])

    system = SYSTEM_PROMPT.format(topics=", ".join(topic.name for topic in topics))
    try:
        ratings = parse_ratings(llm.complete(system, build_request(entries)))
    except LlmError as error:
        log.warning("LLM недоступна, %s без неё: %s", "оценка", error)
        ratings = {}
    if not ratings:
        return list(entries[:max_items])

    rated = [
        replace(entry, rating=ratings[number])
        for number, entry in enumerate(entries, start=1)
        if ratings.get(number, 0) >= min_rating
    ]
    rated.sort(key=lambda entry: (entry.rating, entry.score), reverse=True)
    return rated[:max_items]
