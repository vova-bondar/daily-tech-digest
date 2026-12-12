import json
from datetime import UTC, datetime

from digest.config import Topic
from digest.filtering import ScoredItem
from digest.llm import LlmError
from digest.models import Item
from digest.rerank import parse_ratings, rerank

TOPICS = [Topic(name="ClickHouse", keywords=["clickhouse"]), Topic(name="LLM", keywords=["llm"])]


def entry(number: int, score: float = 1.0) -> ScoredItem:
    item = Item(
        source="Хабр",
        title=f"Статья {number}",
        url=f"https://habr.com/ru/articles/{number}",
        published_at=datetime(2026, 12, 12, tzinfo=UTC),
    )
    return ScoredItem(item=item, score=score, topics=("LLM",))


class FakeLlm:
    def __init__(self, ratings: dict[int, int] | None = None, error: bool = False) -> None:
        self.ratings = ratings or {}
        self.error = error
        self.system = ""

    def complete(self, system: str, user: str) -> str:
        self.system = system
        if self.error:
            raise LlmError("недоступно")
        payload = [{"id": key, "rating": value} for key, value in self.ratings.items()]
        return json.dumps({"ratings": payload})


def titles(entries: list[ScoredItem]) -> list[str]:
    return [scored.item.title for scored in entries]


def test_parse_ratings_clamps_values_and_ignores_garbage():
    assert parse_ratings('{"ratings": [{"id": 1, "rating": 15}, {"id": 2, "rating": -3}]}') == {
        1: 10,
        2: 0,
    }
    assert parse_ratings("оценок нет") == {}
    assert parse_ratings('{"ratings": [{"id": "x", "rating": 5}]}') == {}


def test_rerank_drops_low_ratings_and_sorts_by_rating():
    llm = FakeLlm({1: 4, 2: 9, 3: 6})

    result = rerank([entry(1, score=3), entry(2), entry(3)], TOPICS, llm, max_items=5)

    assert titles(result) == ["Статья 2", "Статья 3"]
    assert [scored.rating for scored in result] == [9, 6]
    assert "ClickHouse, LLM" in llm.system


def test_rerank_breaks_rating_ties_by_keyword_score():
    result = rerank([entry(1, score=1), entry(2, score=2)], TOPICS, FakeLlm({1: 7, 2: 7}), 5)

    assert titles(result) == ["Статья 2", "Статья 1"]


def test_rerank_keeps_keyword_order_without_llm_or_ratings():
    entries = [entry(1), entry(2), entry(3)]

    assert titles(rerank(entries, TOPICS, None, max_items=2)) == ["Статья 1", "Статья 2"]
    assert titles(rerank(entries, TOPICS, FakeLlm(error=True), 2)) == ["Статья 1", "Статья 2"]
    assert titles(rerank(entries, TOPICS, FakeLlm({}), 2)) == ["Статья 1", "Статья 2"]
