"""Endpoint and key safety shared by every connector: the URL guard judges the host the
HTTP client will really connect to, and a key never ends up in an error message."""

from __future__ import annotations

import pytest
import requests
from fastapi.testclient import TestClient

from myrtia.connectors.base import Status
from myrtia.connectors.factory import build_target_connector, role_auth
from myrtia.security import url_block_reason

KEY = "k3y-0123456789abcdef"


@pytest.mark.parametrize("url", [
    # urllib reads the host after the "@"; requests connects to the one before the "\\"
    "http://169.254.169.254\\@example.com/v1",
    "https://evil.example\\@models.example/v1",
    "http://127.0.0.1:11434/v1\r\nX-Evil: 1",
    "http://127.0.0.1 /v1",
    "http://127.0.0.1:notaport/v1",
    "http://[fd00:ec2::254]/latest",      # AWS metadata over IPv6 (not link-local)
    "http://100.100.100.200/latest",      # Alibaba Cloud metadata
    "http://[::ffff:169.254.169.254]/v1",
])
def test_unsafe_urls_are_blocked(url: str) -> None:
    assert url_block_reason(url)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:11434/v1", "http://[::1]:8000/v1", "http://192.168.1.20:8000/v1",
    "http://localhost:11434", "HTTP://LOCALHOST:11434/v1",
])
def test_local_model_servers_stay_allowed(url: str) -> None:
    assert url_block_reason(url) is None


@pytest.mark.parametrize("endpoint, inherits", [
    ("https://models.example/other-model/v1", True),
    ("https://MODELS.example:443/v1", True),
    ("https://models.example:8443/v1", False),
    ("http://models.example/v1", False),              # never downgrade to clear text
    ("https://models.example.evil.test/v1", False),
    ("https://models.example@evil.test/v1", False),
    ("https://evil.test\\@models.example/v1", False),
    ("", False),
    (None, False),
    ("not a url", False),
])
def test_target_key_is_shared_only_with_the_same_server(endpoint, inherits) -> None:
    cfg = {"api_key": KEY, "auth_header": "X-Key", "target_base_url": "https://models.example/m/v1"}
    assert role_auth(cfg, "aux", endpoint) == ((KEY, "X-Key") if inherits else (None, None))


def _connector(kind: str, key: str = KEY):
    return build_target_connector({"kind": kind, "base_url": "http://127.0.0.1:9/v1",
                                   "model": "m", "api_key": key})


KINDS = ["openai_chat", "anthropic", "http_agent"]


@pytest.mark.parametrize("kind", KINDS)
def test_pasted_whitespace_around_a_key_is_dropped(kind: str) -> None:
    assert _connector(kind, f"  {KEY}\n").api_key == KEY


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("bad", [f"line\n{KEY}", f"{KEY}\u2019"])
def test_a_malformed_key_is_refused_without_repeating_it(kind: str, bad: str) -> None:
    with pytest.raises(ValueError) as err:
        _connector(kind, bad)
    assert KEY not in str(err.value)


@pytest.mark.parametrize("kind", KINDS)
def test_errors_never_repeat_the_key(kind: str, monkeypatch) -> None:
    class Rejected:
        status_code = 401
        text = f'{{"error": "Incorrect API key provided: {KEY}"}}'

    monkeypatch.setattr("myrtia.connectors.base.requests.post", lambda *_a, **_k: Rejected())
    resp = _connector(kind).generate("hi")
    assert resp.status == Status.ERROR and "401" in resp.error_message
    assert KEY not in resp.error_message

    def boom(*_a, **_k):
        raise requests.RequestException(f"bad header {KEY}")

    monkeypatch.setattr("myrtia.connectors.base.requests.post", boom)
    resp = _connector(kind).generate("hi")
    assert resp.status == Status.ERROR and KEY not in resp.error_message


def test_chat_proxy_errors_never_repeat_the_key(monkeypatch) -> None:
    from myrtia.api.app import app

    def boom(*_a, **_k):
        raise requests.RequestException(f"bad header {KEY}")

    monkeypatch.setattr("requests.post", boom)
    body = {"base_url": "http://127.0.0.1:9/v1", "model": "m", "api_key": KEY,
            "messages": [{"role": "user", "content": "hi"}]}
    client = TestClient(app)
    for path in ("/chat", "/chat/stream"):
        reply = client.post(path, json=body)
        assert "bad header" in reply.text and KEY not in reply.text


@pytest.mark.parametrize("endpoints, own_key, sent", [
    ({"ollama_endpoint": "https://models.example/a/v1"}, None, KEY),
    ({"ollama_endpoint": "http://10.0.0.5:8000/v1"}, None, None),
    ({"ollama_endpoint": "https://models.example/a/v1",
      "judge_endpoint": "https://other.example/v1"}, None, None),
    ({"ollama_endpoint": "https://models.example/a/v1",
      "model_endpoints": {"m": "https://other.example/v1"}}, None, None),
    ({"ollama_endpoint": "http://10.0.0.5:8000/v1"}, "council-key", "council-key"),
])
def test_council_gets_the_target_key_only_on_the_target_server(endpoints, own_key, sent) -> None:
    pytest.importorskip("ares_council")
    from myrtia.plugins import council
    cfg = {"api_key": KEY, "target_base_url": "https://models.example/m/v1", **endpoints}
    if own_key:
        cfg["aux_api_key"] = own_key
    attack = council._build(cfg, object(), crescendo=False)
    assert attack.api_key == sent


def test_council_calls_do_not_follow_redirects(monkeypatch) -> None:
    ares_council = pytest.importorskip("ares_council")
    import asyncio
    import inspect
    from myrtia.plugins import council

    seen: dict = {}

    def fake_post(_url, **kwargs):
        seen.update(kwargs)
        raise requests.RequestException("stop")

    module = inspect.getmodule(ares_council.CouncilAttack)
    monkeypatch.setattr(module.requests, "post", fake_post)
    attack = council._build({"ollama_endpoint": "http://127.0.0.1:9"}, object(), crescendo=False)
    asyncio.run(attack._query_model("ollama/m", [{"role": "user", "content": "hi"}], 16))
    assert seen["allow_redirects"] is False
