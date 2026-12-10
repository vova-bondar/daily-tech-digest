from datetime import UTC, datetime

from digest.config import Topic
from digest.filtering import mentions, score_item, select_relevant
from digest.models import Item

TOPICS = [
    Topic(name="ClickHouse", keywords=["clickhouse"], weight=2.0),
    Topic(name="AI", keywords=["ai", "нейросет"]),
    Topic(name="C/C++", keywords=["c++"]),
]


def make_item(title: str, hour: int = 12, summary: str = "") -> Item:
    return Item(
        source="Хабр",
        title=title,
        url=f"https://habr.com/{hour}/{len(title)}",
        published_at=datetime(2026, 12, 10, hour, tzinfo=UTC),
        summary=summary,
    )


def test_short_keywords_match_whole_words_only():
    assert mentions("open ai models", "ai")
    assert not mentions("email campaign", "ai")
    assert not mentions("airflow 3", "ai")


def test_long_keywords_match_word_beginnings():
    assert mentions("обучаем нейросети на gpu", "нейросет")
    assert not mentions("антинейросетевой", "нейросет")


def test_symbols_in_keywords_are_literal():
    assert mentions("modern c++ in 2026", "c++")


def test_score_sums_weights_of_matched_topics():
    scored = score_item(make_item("ClickHouse и AI", summary="Векторный поиск"), TOPICS)

    assert scored.score == 3.0
    assert scored.topics == ("ClickHouse", "AI")


def test_select_relevant_drops_noise_and_sorts_by_score_then_date():
    items = [
        make_item("Новая нейросеть для кода", hour=9),
        make_item("Рецепт пирога", hour=10),
        make_item("ClickHouse 26.1", hour=8),
        make_item("AI пишет тесты", hour=11),
    ]

    selected = select_relevant(items, TOPICS, min_score=1.0, max_items=2)

    assert [entry.item.title for entry in selected] == ["ClickHouse 26.1", "AI пишет тесты"]
