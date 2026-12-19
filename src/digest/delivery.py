import os
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import httpx

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


class DeliveryError(RuntimeError):
    pass


def save_markdown(directory: Path, day: date, text: str, prefix: str = "") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{prefix}{day.isoformat()}.md"
    path.write_text(text, encoding="utf-8")
    return path


class TelegramSender:
    def __init__(self, token: str, client: httpx.Client, chat_id: str | None = None) -> None:
        self.token = token
        self.client = client
        self.chat_id = chat_id

    def call(self, method: str, **params) -> dict:
        response = self.client.post(
            TELEGRAM_API.format(token=self.token, method=method), json=params
        )
        payload = response.json()
        if not payload.get("ok"):
            raise DeliveryError(
                f"Telegram {method}: {payload.get('description', response.status_code)}"
            )
        return payload["result"]

    def find_chat_id(self) -> str:
        updates = self.call("getUpdates")
        chats = [
            update["message"]["chat"]["id"]
            for update in updates
            if "message" in update and "chat" in update["message"]
        ]
        if not chats:
            raise DeliveryError("Боту ещё никто не написал: отправьте ему /start")
        return str(chats[-1])

    def send(self, messages: Sequence[str]) -> None:
        chat_id = self.chat_id or self.find_chat_id()
        for text in messages:
            self.call(
                "sendMessage",
                chat_id=chat_id,
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )


def telegram_from_env(client: httpx.Client) -> TelegramSender | None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        return None
    return TelegramSender(token, client, chat_id=os.environ.get("TELEGRAM_CHAT_ID"))
