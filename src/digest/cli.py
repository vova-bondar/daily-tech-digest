import argparse
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from digest import __version__
from digest.config import load_config
from digest.delivery import DeliveryError, save_markdown, telegram_from_env
from digest.llm import LlmClient, LlmError, client_from_env
from digest.pipeline import run_digest
from digest.render import render_markdown, render_telegram
from digest.sources import build_sources
from digest.storage import Storage
from digest.weekly import WEEK, top_of_week, week_title

HTTP_TIMEOUT = httpx.Timeout(30.0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="digest", description="Дайджест новостей DE и ML")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")

    run = commands.add_parser("run", help="собрать дайджест за последние сутки")
    run.add_argument("--config", type=Path, default=Path("config.yaml"))
    run.add_argument("--db", type=Path, default=Path("data/history.sqlite"))
    run.add_argument("--out", type=Path, default=Path("digests"))
    run.add_argument("--since-hours", type=int, default=24)
    run.add_argument(
        "--dry-run", action="store_true", help="напечатать дайджест и ничего не сохранять"
    )

    weekly = commands.add_parser("weekly", help="собрать главное за последние семь дней")
    weekly.add_argument("--config", type=Path, default=Path("config.yaml"))
    weekly.add_argument("--db", type=Path, default=Path("data/history.sqlite"))
    weekly.add_argument("--out", type=Path, default=Path("digests"))
    return parser


def weekly_command(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    end = datetime.now(UTC).date()
    with Storage(args.db) as storage:
        top = top_of_week(storage, config.topics, end)

    title = week_title(end - WEEK, end)
    path = save_markdown(args.out, end, render_markdown(top, end, title=title), prefix="weekly-")
    logging.info("Недельная сводка: %d статей, %s", len(top), path)

    with httpx.Client(timeout=HTTP_TIMEOUT) as http:
        telegram = telegram_from_env(http)
        if telegram is not None:
            try:
                telegram.send(render_telegram(top, end, title=title))
            except (DeliveryError, httpx.HTTPError) as error:
                logging.warning("Telegram не отправлен: %s", error)
    return 0


def connect_llm(http: httpx.Client) -> LlmClient | None:
    try:
        llm = client_from_env(http)
    except LlmError as error:
        logging.warning("LLM недоступна, выпуск будет без выжимок и оценок: %s", error)
        return None
    if llm is None:
        logging.info("Ключ LLM не задан, выпуск будет без выжимок и оценок")
    return llm


def run_command(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    now = datetime.now(UTC)
    args.db.parent.mkdir(parents=True, exist_ok=True)

    with (
        httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=True) as http,
        Storage(args.db) as storage,
    ):
        llm = connect_llm(http)
        result = run_digest(
            config,
            build_sources(config, http),
            storage,
            since=now - timedelta(hours=args.since_hours),
            day=now.date(),
            output_dir=args.out,
            llm=llm,
            telegram=telegram_from_env(http),
            dry_run=args.dry_run,
        )

    logging.info(
        "Собрано %d, новых %d, в дайджесте %d",
        result.collected,
        result.fresh,
        len(result.selected),
    )
    if result.failed_sources:
        logging.warning("Не ответили: %s", ", ".join(result.failed_sources))
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return run_command(args)
    if args.command == "weekly":
        return weekly_command(args)
    build_parser().print_help()
    return 0
