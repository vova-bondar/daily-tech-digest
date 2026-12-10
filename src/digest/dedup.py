import re
from collections.abc import Iterable
from dataclasses import replace
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from digest.models import Item

TRACKING_PARAMS = {"fbclid", "gclid", "yclid", "ref", "source", "mc_cid", "mc_eid"}
ARXIV_PATH = re.compile(r"^/(?:abs|pdf)/(?P<id>[^/]+?)(?:v\d+)?(?:\.pdf)?$")


def is_tracking_param(name: str) -> bool:
    return name.startswith("utm_") or name in TRACKING_PARAMS


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/") or "/"

    if host == "arxiv.org" and (match := ARXIV_PATH.match(path)):
        path = f"/abs/{match['id']}"

    query = urlencode(
        sorted(
            (name, value) for name, value in parse_qsl(parts.query) if not is_tracking_param(name)
        )
    )
    return urlunsplit(("https", host, path, query, ""))


def drop_duplicate_urls(items: Iterable[Item]) -> list[Item]:
    unique: dict[str, Item] = {}
    for item in items:
        url = normalize_url(item.url)
        if url not in unique:
            unique[url] = replace(item, url=url)
    return list(unique.values())


def title_key(title: str) -> str:
    words = re.findall(r"\w+", title.lower())
    return " ".join(words)


def numbers(key: str) -> list[str]:
    return re.findall(r"\d+", key)


def are_similar(first: str, second: str, threshold: float) -> bool:
    if numbers(first) != numbers(second):
        return False
    return SequenceMatcher(None, first, second).ratio() >= threshold


def drop_similar_titles(items: Iterable[Item], threshold: float = 0.88) -> list[Item]:
    kept: list[tuple[str, Item]] = []
    for item in items:
        key = title_key(item.title)
        if not any(are_similar(key, kept_key, threshold) for kept_key, _ in kept):
            kept.append((key, item))
    return [item for _, item in kept]
