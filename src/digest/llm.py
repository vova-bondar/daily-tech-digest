import os
import time
from typing import Protocol

import httpx

DEFAULT_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}


class LlmError(RuntimeError):
    pass


class LlmClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class ChatClient:
    def __init__(
        self,
        api_key: str,
        client: httpx.Client,
        model: str = DEFAULT_MODEL,
        url: str = DEFAULT_URL,
        attempts: int = 3,
        backoff_seconds: float = 2.0,
    ) -> None:
        self.api_key = api_key
        self.client = client
        self.model = model
        self.url = url
        self.attempts = attempts
        self.backoff_seconds = backoff_seconds

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        response = self.post_with_retries(payload)
        try:
            return response.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as error:
            snippet = response.text[:200] or "пустой ответ"
            kind = response.headers.get("content-type", "без content-type")
            raise LlmError(
                f"Непонятный ответ от {self.url} ({response.status_code}, {kind}): {snippet}"
            ) from error

    def post_with_retries(self, payload: dict) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        for attempt in range(1, self.attempts + 1):
            try:
                response = self.client.post(
                    self.url, json=payload, headers=headers, follow_redirects=False
                )
            except httpx.HTTPError as error:
                raise LlmError(f"Нет связи с {self.url}: {error}") from error
            if response.status_code not in RETRYABLE_STATUSES:
                break
            if attempt < self.attempts:
                time.sleep(self.backoff_seconds * attempt)
        if response.is_error:
            raise LlmError(f"{self.url} ответил {response.status_code}: {response.text[:200]}")
        return response


def client_from_env(http: httpx.Client) -> ChatClient | None:
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        return None
    return ChatClient(
        api_key,
        http,
        model=os.environ.get("DIGEST_MODEL") or DEFAULT_MODEL,
        url=os.environ.get("DIGEST_LLM_URL") or DEFAULT_URL,
    )
