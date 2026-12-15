import argparse
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from digest import __version__
from digest.config import load_config
from digest.delivery import telegram_from_env
from digest.llm import client_from_env
from digest.pipeline import run_digest
from digest.sources import build_sources
from digest.storage import Storage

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
    return parser


def run_command(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    now = datetime.now(UTC)
    args.db.parent.mkdir(parents=True, exist_ok=True)

    with (
        httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=True) as http,
        Storage(args.db) as storage,
    ):
        result = run_digest(
            config,
            build_sources(config, http),
            storage,
            since=now - timedelta(hours=args.since_hours),
            day=now.date(),
            output_dir=args.out,
            llm=client_from_env(http),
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
    build_parser().print_help()
    return 0
