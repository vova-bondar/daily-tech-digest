from datetime import UTC, date, datetime

from digest.filtering import ScoredItem
from digest.models import Item
from digest.render import human_date, render_markdown, render_telegram, split_messages

DAY = date(2026, 12, 13)


def entry(title: str, topics: tuple[str, ...], summary: str = "Коротко о главном") -> ScoredItem:
    item = Item(
        source="Хабр",
        title=title,
        url=f"https://habr.com/ru/articles/{len(title)}",
        published_at=datetime(2026, 12, 13, tzinfo=UTC),
        summary=summary,
    )
    return ScoredItem(item=item, score=1.0, topics=topics)


def test_human_date_uses_genitive_month():
    assert human_date(DAY) == "13 декабря 2026"


def test_markdown_groups_items_by_first_topic():
    text = render_markdown(
        [
            entry("ClickHouse 26.1", ("ClickHouse", "SQL")),
            entry("Новый Llama", ("LLM",)),
            entry("Проекции в ClickHouse", ("ClickHouse",)),
            entry("Без темы", ()),
        ],
        DAY,
    )

    assert text.startswith("# Дайджест за 13 декабря 2026\n")
    assert text.index("## ClickHouse") < text.index("## LLM") < text.index("## Разное")
    assert text.index("Проекции в ClickHouse") < text.index("## LLM")
    assert "### [Новый Llama](https://habr.com/ru/articles/11)\n_Хабр_\n\nКоротко о главном" in text


def test_markdown_for_empty_day():
    assert "ничего подходящего" in render_markdown([], DAY)


def test_telegram_escapes_html():
    [message] = render_telegram([entry("<script> & C++", ("C/C++",), summary="a < b")], DAY)

    assert "&lt;script&gt; &amp; C++" in message
    assert "a &lt; b" in message
    assert message.startswith("<b>Дайджест за 13 декабря 2026</b>")


def test_split_messages_respects_limit():
    blocks = ["a" * 40, "b" * 40, "c" * 40]

    messages = split_messages(blocks, limit=90)

    assert messages == ["a" * 40 + "\n\n" + "b" * 40, "c" * 40]
    assert all(len(message) <= 90 for message in messages)


def test_split_messages_cuts_oversized_block():
    assert split_messages(["x" * 120], limit=100) == ["x" * 100]


def test_markdown_with_custom_title_and_footer():
    text = render_markdown(
        [entry("ClickHouse 26.1", ("ClickHouse",))],
        DAY,
        title="Главное за неделю",
        footer="Просмотрено 10, новых 5, в выпуске 1",
    )

    assert text.startswith("# Главное за неделю\n")
    assert text.endswith("---\n\n_Просмотрено 10, новых 5, в выпуске 1_\n")


def test_telegram_footer_is_last_block():
    [message] = render_telegram([], DAY, footer="Не ответили: Хабр")

    assert message.endswith("<i>Не ответили: Хабр</i>")
