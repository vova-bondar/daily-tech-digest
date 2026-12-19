import html
from collections.abc import Sequence
from datetime import date

from digest.filtering import ScoredItem

TELEGRAM_LIMIT = 4096
OTHER_TOPIC = "Разное"
MONTHS = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


def human_date(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def group_by_topic(entries: Sequence[ScoredItem]) -> dict[str, list[ScoredItem]]:
    groups: dict[str, list[ScoredItem]] = {}
    for entry in entries:
        topic = entry.topics[0] if entry.topics else OTHER_TOPIC
        groups.setdefault(topic, []).append(entry)
    return groups


def daily_title(day: date) -> str:
    return f"Дайджест за {human_date(day)}"


def render_markdown(
    entries: Sequence[ScoredItem],
    day: date,
    title: str | None = None,
    footer: str = "",
) -> str:
    lines = [f"# {title or daily_title(day)}", ""]
    if not entries:
        lines.append("Сегодня ничего подходящего не нашлось.")
    for topic, group in group_by_topic(entries).items():
        lines += [f"## {topic}", ""]
        for entry in group:
            item = entry.item
            lines += [f"### [{item.title}]({item.url})", f"_{item.source}_", ""]
            if item.summary:
                lines += [item.summary, ""]
    if footer:
        lines += ["---", "", f"_{footer}_"]
    return "\n".join(lines).rstrip() + "\n"


def telegram_blocks(
    entries: Sequence[ScoredItem],
    day: date,
    title: str | None = None,
    footer: str = "",
) -> list[str]:
    blocks = [f"<b>{html.escape(title or daily_title(day))}</b>"]
    if not entries:
        blocks.append("Сегодня ничего подходящего не нашлось.")
    for topic, group in group_by_topic(entries).items():
        blocks.append(f"<b>{html.escape(topic)}</b>")
        for entry in group:
            item = entry.item
            link = f'<a href="{html.escape(item.url)}">{html.escape(item.title)}</a>'
            source = f"<i>{html.escape(item.source)}</i>"
            blocks.append("\n".join(filter(None, (link, source, html.escape(item.summary)))))
    if footer:
        blocks.append(f"<i>{html.escape(footer)}</i>")
    return blocks


def split_messages(blocks: Sequence[str], limit: int = TELEGRAM_LIMIT) -> list[str]:
    messages: list[str] = []
    current = ""
    for block in blocks:
        block = block[:limit]
        candidate = f"{current}\n\n{block}" if current else block
        if len(candidate) <= limit:
            current = candidate
            continue
        messages.append(current)
        current = block
    if current:
        messages.append(current)
    return messages


def render_telegram(
    entries: Sequence[ScoredItem],
    day: date,
    title: str | None = None,
    footer: str = "",
) -> list[str]:
    return split_messages(telegram_blocks(entries, day, title, footer))
