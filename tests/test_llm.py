import httpx
import pytest

from digest.llm import (
    DEFAULT_MODEL,
    DEFAULT_URL,
    GIGACHAT_MODEL,
    GIGACHAT_OAUTH_URL,
    GIGACHAT_URL,
    ChatClient,
    LlmError,
    client_from_env,
)


def reply(text: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


def make_client(*responses: httpx.Response, requests: list | None = None) -> ChatClient:
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        return queue.pop(0)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    return ChatClient("secret", http, backoff_seconds=0)


def test_complete_sends_chat_request_and_returns_text():
    requests: list[httpx.Request] = []
    client = make_client(httpx.Response(200, json=reply("Привет")), requests=requests)

    assert client.complete("Ты редактор", "Сократи текст") == "Привет"

    request = requests[0]
    assert str(request.url) == DEFAULT_URL
    assert request.headers["Authorization"] == "Bearer secret"
    body = httpx.Response(200, content=request.content).json()
    assert [message["role"] for message in body["messages"]] == ["system", "user"]


def test_complete_retries_rate_limits():
    client = make_client(
        httpx.Response(429, text="slow down"),
        httpx.Response(503, text="busy"),
        httpx.Response(200, json=reply("Готово")),
    )

    assert client.complete("system", "user") == "Готово"


def test_complete_gives_up_after_last_attempt():
    client = make_client(*(httpx.Response(429, text="slow down") for _ in range(3)))

    with pytest.raises(LlmError, match="429"):
        client.complete("system", "user")


def test_client_errors_are_not_retried():
    requests: list[httpx.Request] = []
    client = make_client(httpx.Response(401, text="bad token"), requests=requests)

    with pytest.raises(LlmError, match="401"):
        client.complete("system", "user")
    assert len(requests) == 1


def test_client_from_env_needs_key(monkeypatch):
    http = httpx.Client()
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("GIGACHAT_AUTH_KEY", raising=False)
    assert client_from_env(http) is None

    monkeypatch.setenv("LLM_API_KEY", "secret")
    monkeypatch.setenv("DIGEST_MODEL", "google/gemma-3-27b-it:free")
    monkeypatch.setenv("DIGEST_LLM_URL", "https://example.com/chat/completions")
    client = client_from_env(http)
    assert client is not None
    assert client.model == "google/gemma-3-27b-it:free"
    assert client.url == "https://example.com/chat/completions"


def test_empty_env_values_fall_back_to_defaults(monkeypatch):
    monkeypatch.delenv("GIGACHAT_AUTH_KEY", raising=False)
    monkeypatch.setenv("LLM_API_KEY", "secret")
    monkeypatch.setenv("DIGEST_MODEL", "")
    monkeypatch.setenv("DIGEST_LLM_URL", "")

    client = client_from_env(httpx.Client())

    assert client.model == DEFAULT_MODEL
    assert client.url == DEFAULT_URL


def test_non_json_answer_becomes_llm_error():
    client = make_client(httpx.Response(200, text=""))

    with pytest.raises(LlmError, match="пустой ответ"):
        client.complete("system", "user")


def test_connection_errors_become_llm_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Name or service not known")

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = ChatClient("secret", http, backoff_seconds=0)

    with pytest.raises(LlmError, match="Нет связи"):
        client.complete("system", "user")


def test_html_answer_reports_content_type():
    client = make_client(httpx.Response(200, text="OK", headers={"content-type": "text/plain"}))

    with pytest.raises(LlmError, match="text/plain"):
        client.complete("system", "user")


def gigachat_http(requests: list[httpx.Request], token_status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if str(request.url) == GIGACHAT_OAUTH_URL:
            return httpx.Response(token_status, json={"access_token": "token", "expires_at": 1})
        return httpx.Response(200, json=reply("Сбер на связи"))

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_gigachat_key_is_exchanged_for_token(monkeypatch):
    monkeypatch.setenv("GIGACHAT_AUTH_KEY", "auth")
    monkeypatch.delenv("DIGEST_MODEL", raising=False)
    monkeypatch.delenv("DIGEST_LLM_URL", raising=False)
    requests: list[httpx.Request] = []

    client = client_from_env(gigachat_http(requests))

    assert client.model == GIGACHAT_MODEL
    assert client.complete("system", "user") == "Сбер на связи"
    oauth, chat = requests
    assert oauth.headers["Authorization"] == "Basic auth"
    assert oauth.content == b"scope=GIGACHAT_API_PERS"
    assert str(chat.url) == GIGACHAT_URL
    assert chat.headers["Authorization"] == "Bearer token"


def test_gigachat_refusal_becomes_llm_error(monkeypatch):
    monkeypatch.setenv("GIGACHAT_AUTH_KEY", "wrong")

    with pytest.raises(LlmError, match="401"):
        client_from_env(gigachat_http([], token_status=401))
