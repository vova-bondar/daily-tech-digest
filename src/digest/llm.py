import os
import time
from typing import Protocol

import httpx

GITHUB_MODELS_URL = "https://models.github.ai/inference/chat/completions"
DEFAULT_MODEL = "openai/gpt-4.1-mini"
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}


class LlmError(RuntimeError):
    pass


class LlmClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class GitHubModelsClient:
    def __init__(
        self,
        token: str,
        client: httpx.Client,
        model: str = DEFAULT_MODEL,
        url: str = GITHUB_MODELS_URL,
        attempts: int = 3,
        backoff_seconds: float = 2.0,
    ) -> None:
        self.token = token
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
            details = ", ".join(
                f"{name}={response.headers[name]}"
                for name in ("content-type", "server", "x-github-request-id")
                if name in response.headers
            )
            status = f"{response.status_code}; {details}"
            raise LlmError(f"Непонятный ответ от {self.url} ({status}): {snippet}") from error

    def post_with_retries(self, payload: dict) -> httpx.Response:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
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
            raise LlmError(f"GitHub Models ответил {response.status_code}: {response.text[:200]}")
        return response


def client_from_env(http: httpx.Client) -> GitHubModelsClient | None:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    return GitHubModelsClient(
        token,
        http,
        model=os.environ.get("DIGEST_MODEL") or DEFAULT_MODEL,
        url=os.environ.get("DIGEST_LLM_URL") or GITHUB_MODELS_URL,
    )
