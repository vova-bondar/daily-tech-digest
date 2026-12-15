import json
from datetime import date

import httpx
import pytest

from digest.delivery import DeliveryError, TelegramSender, save_markdown, telegram_from_env


def test_save_markdown_writes_dated_file(tmp_path):
    path = save_markdown(tmp_path / "digests", date(2026, 12, 13), "# Дайджест\n")

    assert path.name == "2026-12-13.md"
    assert path.read_text(encoding="utf-8") == "# Дайджест\n"


class FakeTelegram:
    def __init__(self, updates: list[dict] | None = None, fail_with: str | None = None) -> None:
        self.updates = updates or []
        self.fail_with = fail_with
        self.sent: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        if self.fail_with:
            return httpx.Response(400, json={"ok": False, "description": self.fail_with})
        if method == "getUpdates":
            return httpx.Response(200, json={"ok": True, "result": self.updates})
        self.sent.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True, "result": {}})

    def sender(self, chat_id: str | None = None) -> TelegramSender:
        client = httpx.Client(transport=httpx.MockTransport(self.handler))
        return TelegramSender("token", client, chat_id=chat_id)


def update(chat_id: int) -> dict:
    return {"update_id": chat_id, "message": {"chat": {"id": chat_id}, "text": "/start"}}


def test_send_uses_latest_chat_from_updates():
    telegram = FakeTelegram(updates=[update(111), {"update_id": 5}, update(222)])

    telegram.sender().send(["первое", "второе"])

    assert [message["chat_id"] for message in telegram.sent] == ["222", "222"]
    assert [message["text"] for message in telegram.sent] == ["первое", "второе"]
    assert telegram.sent[0]["parse_mode"] == "HTML"


def test_send_prefers_configured_chat():
    telegram = FakeTelegram()

    telegram.sender(chat_id="42").send(["привет"])

    assert telegram.sent[0]["chat_id"] == "42"


def test_send_without_any_chat_explains_what_to_do():
    with pytest.raises(DeliveryError, match="/start"):
        FakeTelegram().sender().send(["привет"])


def test_telegram_errors_are_raised():
    with pytest.raises(DeliveryError, match="chat not found"):
        FakeTelegram(fail_with="chat not found").sender(chat_id="1").send(["привет"])


def test_telegram_from_env(monkeypatch):
    client = httpx.Client()
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    assert telegram_from_env(client) is None

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    sender = telegram_from_env(client)
    assert sender is not None
    assert sender.chat_id == "42"
