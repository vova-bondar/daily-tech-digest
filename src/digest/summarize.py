import json
import logging
import re
from collections.abc import Sequence
from dataclasses import replace

from digest.llm import LlmClient, LlmError
from digest.models import Item

FALLBACK_LENGTH = 280
BATCH_SIZE = 10
log = logging.getLogger(__name__)
JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)

SYSTEM_PROMPT = """\
Ты пишешь ежедневный дайджест для дата-инженера, который интересуется ML и LLM.
Для каждой статьи напиши выжимку на русском в 2–3 предложения: что произошло или что предлагают
авторы и чем это полезно на практике. Без вступлений, оценок вроде «интересная статья» и эмодзи.
Термины, названия продуктов и библиотек оставляй как есть.
Ответь только JSON вида {"summaries": [{"id": 1, "text": "..."}]}.
"""


def shorten(text: str, limit: int = FALLBACK_LENGTH) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return f"{cut}…"


def build_request(items: Sequence[Item]) -> str:
    blocks = [
        f"[{number}] {item.title}\nИсточник: {item.source}\n{shorten(item.summary, 1500)}"
        for number, item in enumerate(items, start=1)
    ]
    return "\n\n".join(blocks)


def parse_summaries(answer: str) -> dict[int, str]:
    match = JSON_BLOCK.search(answer)
    if match is None:
        return {}
    try:
        entries = json.loads(match.group())["summaries"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}
    return {
        int(entry["id"]): entry["text"].strip()
        for entry in entries
        if isinstance(entry, dict) and entry.get("text")
    }


def summarize_batch(items: Sequence[Item], llm: LlmClient) -> list[Item]:
    try:
        summaries = parse_summaries(llm.complete(SYSTEM_PROMPT, build_request(items)))
    except LlmError as error:
        log.warning("LLM недоступна, %s без неё: %s", "выжимки", error)
        summaries = {}
    return [
        replace(item, summary=summaries.get(number) or shorten(item.summary))
        for number, item in enumerate(items, start=1)
    ]


def summarize(items: Sequence[Item], llm: LlmClient | None) -> list[Item]:
    if llm is None:
        return [replace(item, summary=shorten(item.summary)) for item in items]
    summarized = []
    for start in range(0, len(items), BATCH_SIZE):
        summarized.extend(summarize_batch(items[start : start + BATCH_SIZE], llm))
    return summarized
