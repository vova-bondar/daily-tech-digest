import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import httpx

from digest.config import Config
from digest.dedup import drop_duplicate_urls, drop_similar_titles
from digest.delivery import DeliveryError, TelegramSender, save_markdown
from digest.filtering import ScoredItem, select_relevant
from digest.llm import LlmClient
from digest.models import Item
from digest.render import render_markdown, render_telegram
from digest.rerank import rerank
from digest.sources import Source
from digest.storage import Storage
from digest.summarize import summarize

log = logging.getLogger(__name__)

CANDIDATES_PER_SLOT = 3


@dataclass
class RunResult:
    collected: int = 0
    fresh: int = 0
    selected: list[ScoredItem] = field(default_factory=list)
    failed_sources: list[str] = field(default_factory=list)
    digest_path: Path | None = None
    sent_to_telegram: bool = False


def run_stats(result: RunResult) -> str:
    stats = (
        f"Просмотрено {result.collected}, новых {result.fresh}, в выпуске {len(result.selected)}"
    )
    if result.failed_sources:
        stats += f". Не ответили: {', '.join(result.failed_sources)}"
    return stats


def collect(sources: Sequence[Source], since: datetime, result: RunResult) -> list[Item]:
    items: list[Item] = []
    for source in sources:
        try:
            fetched = source.fetch(since)
        except (httpx.HTTPError, ValueError) as error:
            log.warning("Источник %s недоступен: %s", source.name, error)
            result.failed_sources.append(source.name)
            continue
        log.info("%s: %d статей", source.name, len(fetched))
        items.extend(fetched)
    return items


def run_digest(
    config: Config,
    sources: Sequence[Source],
    storage: Storage,
    since: datetime,
    day: date,
    output_dir: Path,
    llm: LlmClient | None = None,
    telegram: TelegramSender | None = None,
    dry_run: bool = False,
) -> RunResult:
    result = RunResult()
    collected = collect(sources, since, result)
    result.collected = len(collected)

    unique = drop_similar_titles(drop_duplicate_urls(collected))
    fresh = storage.only_new(unique)
    result.fresh = len(fresh)

    candidates = select_relevant(
        fresh, config.topics, config.min_score, config.max_items * CANDIDATES_PER_SLOT
    )
    chosen = rerank(candidates, config.topics, llm, config.max_items)
    summarized = summarize([entry.item for entry in chosen], llm)
    result.selected = [
        ScoredItem(item=item, score=entry.score, topics=entry.topics, rating=entry.rating)
        for entry, item in zip(chosen, summarized, strict=True)
    ]

    footer = run_stats(result)
    markdown = render_markdown(result.selected, day, footer=footer)
    if dry_run:
        print(markdown)
        return result

    result.digest_path = save_markdown(output_dir, day, markdown)
    storage.save(fresh)
    storage.mark_delivered([entry.item for entry in result.selected], day)
    if telegram is not None:
        try:
            telegram.send(render_telegram(result.selected, day, footer=footer))
            result.sent_to_telegram = True
        except (DeliveryError, httpx.HTTPError) as error:
            log.warning("Telegram не отправлен: %s", error)
    return result
