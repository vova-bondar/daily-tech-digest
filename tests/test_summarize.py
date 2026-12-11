import json
from datetime import UTC, datetime

from digest.llm import LlmError
from digest.models import Item
from digest.summarize import BATCH_SIZE, build_request, parse_summaries, shorten, summarize


def make_item(number: int, summary: str = "Длинное описание статьи") -> Item:
    return Item(
        source="Хабр",
        title=f"Статья {number}",
        url=f"https://habr.com/ru/articles/{number}",
        published_at=datetime(2026, 12, 11, tzinfo=UTC),
        summary=summary,
    )


class FakeLlm:
    def __init__(self, answer_for=None, error: bool = False) -> None:
        self.answer_for = answer_for or (lambda request: "")
        self.error = error
        self.requests: list[str] = []

    def complete(self, system: str, user: str) -> str:
        self.requests.append(user)
        if self.error:
            raise LlmError("недоступно")
        return self.answer_for(user)


def answer(*texts: str) -> str:
    summaries = [{"id": number, "text": text} for number, text in enumerate(texts, start=1)]
    return "Вот ответ:\n" + json.dumps({"summaries": summaries}, ensure_ascii=False)


def test_shorten_cuts_on_word_boundary():
    assert shorten("один два три четыре", limit=12) == "один два…"
    assert shorten("коротко") == "коротко"


def test_build_request_numbers_items():
    request = build_request([make_item(1), make_item(2)])

    assert request.startswith("[1] Статья 1\nИсточник: Хабр")
    assert "[2] Статья 2" in request


def test_parse_summaries_reads_json_inside_text():
    assert parse_summaries(answer("Первая", "Вторая")) == {1: "Первая", 2: "Вторая"}


def test_parse_summaries_survives_garbage():
    assert parse_summaries("не JSON") == {}
    assert parse_summaries('{"summaries": "oops"}') == {}


def test_summarize_uses_llm_text_and_falls_back_for_missing():
    llm = FakeLlm(lambda request: answer("Выжимка первой"))

    result = summarize([make_item(1), make_item(2, summary="Своё описание")], llm)

    assert [item.summary for item in result] == ["Выжимка первой", "Своё описание"]


def test_summarize_splits_into_batches():
    llm = FakeLlm()

    summarize([make_item(number) for number in range(BATCH_SIZE + 3)], llm)

    assert len(llm.requests) == 2


def test_summarize_without_llm_or_on_error_shortens_descriptions():
    long_item = make_item(1, summary="слово " * 100)

    for llm in (None, FakeLlm(error=True)):
        [item] = summarize([long_item], llm)
        assert item.summary.endswith("…")
        assert len(item.summary) <= 281
