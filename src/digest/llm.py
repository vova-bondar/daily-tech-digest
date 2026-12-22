import os
import time
from typing import Protocol
from uuid import uuid4

import httpx

DEFAULT_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
GIGACHAT_URL = "https://api.giga.chat/v1/chat/completions"
GIGACHAT_OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
GIGACHAT_MODEL = "GigaChat-2-Pro"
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


def gigachat_token(auth_key: str, client: httpx.Client) -> str:
    headers = {
        "Authorization": f"Basic {auth_key}",
        "RqUID": str(uuid4()),
        "Accept": "application/json",
    }
    try:
        response = client.post(
            GIGACHAT_OAUTH_URL, data={"scope": "GIGACHAT_API_PERS"}, headers=headers
        )
    except httpx.HTTPError as error:
        raise LlmError(f"Нет связи с GigaChat: {error}") from error
    if response.is_error:
        raise LlmError(f"GigaChat не выдал токен ({response.status_code}): {response.text[:200]}")
    return response.json()["access_token"]


def client_from_env(http: httpx.Client) -> ChatClient | None:
    model = os.environ.get("DIGEST_MODEL")
    url = os.environ.get("DIGEST_LLM_URL")
    gigachat_key = os.environ.get("GIGACHAT_AUTH_KEY")
    if gigachat_key:
        token = gigachat_token(gigachat_key, http)
        return ChatClient(token, http, model=model or GIGACHAT_MODEL, url=url or GIGACHAT_URL)
    api_key = os.environ.get("LLM_API_KEY")
    if api_key:
        return ChatClient(api_key, http, model=model or DEFAULT_MODEL, url=url or DEFAULT_URL)
    return None
