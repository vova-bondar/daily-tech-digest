import json
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from digest.cli import main

CONFIG = """
sources:
  - name: Блог ClickHouse
    kind: rss
    url: https://blog.example.com/feed
  - name: Релизы
    kind: github_releases
    repos: [ClickHouse/ClickHouse]
topics:
  - name: ClickHouse
    keywords: [clickhouse]
    weight: 2.0
  - name: SQL
    keywords: [sql, join]
min_score: 1.0
max_items: 10
"""


def rss_feed(published: datetime) -> str:
    date = format_datetime(published)
    return f"""<?xml version="1.0"?>
<rss version="2.0"><channel><title>Блог</title>
<item>
  <title>ClickHouse ускорил JOIN в три раза</title>
  <link>https://blog.example.com/fast-join?utm_source=rss</link>
  <pubDate>{date}</pubDate>
  <description>Разбираем новый алгоритм соединения таблиц в SQL.</description>
</item>
<item>
  <title>Рецепт пирога с яблоками</title>
  <link>https://blog.example.com/pie</link>
  <pubDate>{date}</pubDate>
  <description>Мука, сахар, яблоки.</description>
</item>
</channel></rss>"""


def release(published: datetime) -> list[dict]:
    return [
        {
            "name": "v25.12",
            "tag_name": "v25.12",
            "html_url": "https://github.com/ClickHouse/ClickHouse/releases/tag/v25.12",
            "published_at": published.isoformat(),
            "draft": False,
            "prerelease": False,
            "body": "Новая версия ClickHouse с параллельным JOIN.",
        }
    ]


def llm_answer(request: httpx.Request) -> dict:
    system = json.loads(request.content)["messages"][0]["content"]
    if "ratings" in system:
        content = {"ratings": [{"id": i, "rating": 8} for i in range(1, 11)]}
    else:
        content = {"summaries": [{"id": i, "text": f"Выжимка номер {i}"} for i in range(1, 11)]}
    return {"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]}


class FakeInternet:
    def __init__(self) -> None:
        self.published = datetime.now(UTC) - timedelta(hours=2)
        self.telegram: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        host, path = request.url.host, request.url.path
        if host == "blog.example.com":
            return httpx.Response(200, text=rss_feed(self.published))
        if host == "api.github.com":
            return httpx.Response(200, json=release(self.published))
        if host == "openrouter.ai":
            return httpx.Response(200, json=llm_answer(request))
        if host == "api.telegram.org" and path.endswith("/getUpdates"):
            return httpx.Response(
                200, json={"ok": True, "result": [{"message": {"chat": {"id": 42}}}]}
            )
        if host == "api.telegram.org" and path.endswith("/sendMessage"):
            self.telegram.append(json.loads(request.content)["text"])
            return httpx.Response(200, json={"ok": True, "result": {}})
        return httpx.Response(404)


@pytest.fixture
def internet(monkeypatch) -> FakeInternet:
    fake = FakeInternet()
    real_client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(fake), **kwargs)
    )
    monkeypatch.setenv("LLM_API_KEY", "key")
    monkeypatch.delenv("GIGACHAT_AUTH_KEY", raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "bot")
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("DIGEST_LLM_URL", raising=False)
    monkeypatch.delenv("DIGEST_MODEL", raising=False)
    return fake


def run(tmp_path) -> str:
    config = tmp_path / "config.yaml"
    config.write_text(CONFIG, encoding="utf-8")
    out = tmp_path / "digests"
    for old in out.glob("*.md"):
        old.unlink()
    args = ["run", "--config", str(config), "--db", str(tmp_path / "h.sqlite"), "--out", str(out)]
    assert main(args) == 0
    [digest] = out.iterdir()
    return digest.read_text(encoding="utf-8")


def test_full_run_collects_ranks_summarizes_and_sends(tmp_path, internet):
    digest = run(tmp_path)

    assert "ClickHouse ускорил JOIN в три раза" in digest
    assert "ClickHouse/ClickHouse: v25.12" in digest
    assert "Выжимка номер" in digest
    assert "пирог" not in digest
    assert "utm_source" not in digest
    assert "Просмотрено 3, новых 3, в выпуске 2" in digest

    assert internet.telegram
    assert "ClickHouse ускорил JOIN" in "".join(internet.telegram)


def test_second_run_does_not_repeat_articles(tmp_path, internet):
    run(tmp_path)
    internet.telegram.clear()

    digest = run(tmp_path)

    assert "ничего подходящего" in digest
    assert "ClickHouse ускорил JOIN" not in digest
