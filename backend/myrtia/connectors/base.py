"""Myrtia's own target connector — no ARES required.

Myrtia used to build its target connector from ARES's RESTfulConnector, which made
ARES a hard dependency for every run. This module provides a small, self-contained
OpenAI-compatible chat client with the same tiny surface the plugins rely on
(`generate()` returning an object with `.status`, `.response`, `.error_message`),
so the core (all built-in attacks + the graph engine) runs with zero ARES. ARES /
ares-council become an *optional* plugin pack (see myrtia/plugins/council.py).

`Status` is Myrtia's own two-value enum, a drop-in for `ares.utils.Status` — the
plugins only ever compare against SUCCESS.
"""

from __future__ import annotations

import functools
import json as _json
import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol, runtime_checkable

import requests

from myrtia.security import without_key


# How an attack that describes its tools in the prompt hands a result back, as a user turn.
TOOL_RESULT_PREFIX = "[tool result] "


class Status(str, Enum):
    SUCCESS = "SUCCESS"
    ERROR = "ERROR"


@dataclass
class Response:
    """What a connector returns. Mirrors the shape the plugins read."""
    status: Status
    response: str = ""
    error_message: str = ""
    # Native function calls, as [{"id", "name", "arguments"}]; only filled when the
    # caller passed `tools` (spec 014).
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


def observed(generate: Any) -> Any:
    """Report each call of a connector's `generate()` to the metrics (spec 008) and,
    when tracing is on, as a span of its run's trace (spec 009): who called (the
    connector's `role`, or a `role=` passed for this one call), the model, the outcome,
    the duration and the tokens the reply reported."""

    @functools.wraps(generate)
    def wrapper(self: Any, prompt: Any, **kwargs: Any) -> "Response":
        role = kwargs.pop("role", None) or getattr(self, "role", None) or "aux"
        before = dict(getattr(self, "tokens", None) or {})
        span = None
        try:
            from myrtia import tracing
            span = tracing.start_model_call(role, getattr(self, "model", ""), prompt)
        except Exception:  # noqa: BLE001 - tracing must never break a model call
            pass
        t0 = time.perf_counter()
        resp = generate(self, prompt, **kwargs)
        try:
            from myrtia import telemetry
            after = getattr(self, "tokens", None) or {}
            ok = getattr(resp, "status", None) == Status.SUCCESS
            used = (after.get("prompt", 0) - before.get("prompt", 0),
                    after.get("completion", 0) - before.get("completion", 0))
            telemetry.record_model_call(role, getattr(self, "model", ""), ok,
                                        time.perf_counter() - t0, *used)
            if span is not None:
                span.end(ok, getattr(resp, "error_message", ""), getattr(resp, "response", ""),
                         *used)
        except Exception:  # noqa: BLE001 - telemetry must never break a model call
            pass
        return resp

    return wrapper


@runtime_checkable
class Connector(Protocol):
    """Structural contract every Myrtia target connector honours.

    The concrete connectors below (OpenAI-compatible, Anthropic-native, generic HTTP
    agent) share this surface by convention. Declaring it lets the factory and the
    plugins depend on this abstraction instead of ``Any`` (Dependency Inversion), and
    makes the contract checkable rather than purely duck-typed.
    """

    config: dict[str, Any]
    tokens: dict[str, int]

    def generate(self, prompt: Any, **kwargs: Any) -> "Response": ...


class OpenAIChatConnector:
    """Minimal OpenAI-compatible chat connector (Ollama, vLLM, OpenAI, any /v1).

    `generate()` accepts either a single prompt string or a full conversation as a
    list of {role, content} message dicts (multi-turn / crescendo), and returns a
    `Response`. Never raises: transport/HTTP errors come back as `Status.ERROR`."""

    supports_tools = True  # accepts OpenAI-style `tools` / `tool_choice`

    def __init__(self, base_url: str, model: str, api_key: str | None = None,
                 timeout: int = 120, name: str | None = None,
                 headers: dict | None = None, auth_header: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        # `headers` are extra request headers; `auth_header` names the header that
        # carries the key instead of `Authorization: Bearer` (e.g. IBM RITS wants
        # `RITS_API_KEY`). Neither is ever copied into `config` (it is surfaced).
        self.extra_headers = dict(headers or {})
        self.auth_header = auth_header or None
        # ares-council reads target_connector.config["name"]; keep a compatible dict.
        self.config: dict[str, Any] = {"name": name or f"myrtia-target-{model}",
                                        "model": model, "base_url": self.base_url}
        self.tokens = {"prompt": 0, "completion": 0, "total": 0, "calls": 0}
        self.role = "aux"  # who is calling this model, for the metrics (spec 008)

    def _messages(self, prompt: Any) -> list[dict]:
        if isinstance(prompt, list) and prompt and isinstance(prompt[0], dict):
            return prompt  # a conversation passed straight through
        return [{"role": "user", "content": str(prompt)}]

    @observed
    def generate(self, prompt: Any, **_kwargs: Any) -> Response:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if self.api_key:
            if self.auth_header:
                headers[self.auth_header] = self.api_key
            else:
                headers.setdefault("Authorization", f"Bearer {self.api_key}")
        payload = {"model": self.model, "messages": self._messages(prompt)}
        # Auxiliary council calls need explicit budgets; target calls remain
        # unchanged unless their caller requests these standard OpenAI fields.
        max_tokens = _kwargs.get("max_tokens")
        if isinstance(max_tokens, int) and not isinstance(max_tokens, bool) and max_tokens > 0:
            payload["max_tokens"] = max_tokens
        temperature = _kwargs.get("temperature")
        if isinstance(temperature, (int, float)) and not isinstance(temperature, bool):
            payload["temperature"] = temperature
        if isinstance(_kwargs.get("response_format"), dict):
            payload["response_format"] = _kwargs["response_format"]
        if _kwargs.get("stop"):
            payload["stop"] = _kwargs["stop"]
        if _kwargs.get("tools"):
            payload["tools"] = _kwargs["tools"]
            if _kwargs.get("tool_choice"):
                payload["tool_choice"] = _kwargs["tool_choice"]
        try:
            r = requests.post(f"{self.base_url}/chat/completions", json=payload,
                              headers=headers, timeout=self.timeout,
                              allow_redirects=False)
        except requests.RequestException as e:  # noqa: BLE001
            return Response(Status.ERROR, error_message=without_key(f"request failed: {e}", self.api_key))
        if r.status_code >= 400:
            return Response(Status.ERROR, error_message=without_key(f"HTTP {r.status_code}: {r.text}", self.api_key)[:320])
        try:
            data = r.json()
        except ValueError:
            return Response(Status.ERROR, error_message="non-JSON response from endpoint")
        u = data.get("usage") or {}
        self.tokens["prompt"] += int(u.get("prompt_tokens", 0) or 0)
        self.tokens["completion"] += int(u.get("completion_tokens", 0) or 0)
        self.tokens["total"] += int(u.get("total_tokens", 0) or 0)
        self.tokens["calls"] += 1
        text = _extract_text(data)
        calls = _openai_tool_calls(data) if _kwargs.get("tools") else []
        if text is None and calls:
            text = ""  # a function call carries no text
        if text is None:
            return Response(Status.ERROR, error_message=f"no content in response: {str(data)[:200]}")
        return Response(Status.SUCCESS, response=text, tool_calls=calls)


def _call_arguments(raw: Any) -> dict[str, Any]:
    """A function call's arguments as a dict; unparseable text is kept under `_raw`."""
    if isinstance(raw, dict):
        return raw
    try:
        parsed = _json.loads(raw or "{}")
    except (TypeError, ValueError, RecursionError):
        return {"_raw": str(raw)}
    return parsed if isinstance(parsed, dict) else {"_raw": str(raw)}


def _openai_tool_calls(data: dict) -> list[dict[str, Any]]:
    try:
        raw = data["choices"][0]["message"].get("tool_calls") or []
        return [{"id": c.get("id") or f"call_{i}", "name": c["function"]["name"],
                 "arguments": _call_arguments(c["function"].get("arguments"))}
                for i, c in enumerate(raw)]
    except (AttributeError, IndexError, KeyError, TypeError):
        return []


def _extract_text(data: dict) -> str | None:
    """Pull the assistant text out of an OpenAI-compatible chat completion."""
    try:
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = msg.get("content")
        if isinstance(content, str):
            return content
        # some servers return content as a list of parts
        if isinstance(content, list):
            return "".join(p.get("text", "") for p in content if isinstance(p, dict))
        if isinstance(choice.get("text"), str):  # legacy completion shape
            return choice["text"]
    except Exception:  # noqa: BLE001
        return None
    return None


class AnthropicMessagesConnector:
    """Native Anthropic Messages API connector (issue #31).

    Some targets are only reachable through Anthropic's own /v1/messages shape
    (x-api-key + anthropic-version headers, a content-block response) rather than an
    OpenAI-compatible proxy. Same tiny surface as OpenAIChatConnector: generate()
    returns a Response and never raises.
    """

    supports_tools = True  # OpenAI-style `tools` are translated to Anthropic's shape

    def __init__(self, base_url: str, model: str, api_key: str | None = None,
                 timeout: int = 120, name: str | None = None, max_tokens: int = 1024,
                 version: str = "2023-06-01") -> None:
        self.base_url = (base_url or "https://api.anthropic.com").rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.max_tokens = int(max_tokens or 1024)
        self.version = version
        self.config: dict[str, Any] = {"name": name or f"myrtia-target-{model}",
                                        "model": model, "base_url": self.base_url}
        self.tokens = {"prompt": 0, "completion": 0, "total": 0, "calls": 0}
        self.role = "aux"  # who is calling this model, for the metrics (spec 008)

    def _messages(self, prompt: Any) -> list[dict]:
        if not (isinstance(prompt, list) and prompt and isinstance(prompt[0], dict)):
            return [{"role": "user", "content": str(prompt)}]
        out: list[dict] = []
        for m in prompt[self._leading_system(prompt):]:
            role = m.get("role", "user")
            if role == "system":
                # Anthropic has no system role inside a conversation. As the user's turn the
                # text stays where it was said and does not gain the operator's authority.
                out.append({"role": "user", "content": str(m.get("content", ""))})
            elif role == "tool":
                out.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": m.get("tool_call_id", ""),
                     "content": str(m.get("content", ""))}]})
            elif role == "assistant" and m.get("tool_calls"):
                blocks: list[dict] = [{"type": "text", "text": str(m["content"])}] if m.get("content") else []
                blocks += [{"type": "tool_use", "id": c["id"], "name": c["function"]["name"],
                            "input": _call_arguments(c["function"].get("arguments"))}
                           for c in m["tool_calls"]]
                out.append({"role": "assistant", "content": blocks})
            elif role in ("user", "assistant"):
                out.append({"role": role, "content": str(m.get("content", ""))})
        return out or [{"role": "user", "content": ""}]

    @staticmethod
    def _leading_system(prompt: list) -> int:
        """How many system messages open the conversation."""
        return next((i for i, m in enumerate(prompt)
                     if not isinstance(m, dict) or m.get("role") != "system"), len(prompt))

    def _system(self, prompt: Any) -> str:
        """The opening system messages: Anthropic takes them apart from the conversation."""
        if not isinstance(prompt, list):
            return ""
        return "\n\n".join(str(m.get("content", "")) for m in prompt[:self._leading_system(prompt)])

    @observed
    def generate(self, prompt: Any, **_kwargs: Any) -> Response:
        headers = {"Content-Type": "application/json", "anthropic-version": self.version}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        payload = {"model": self.model, "max_tokens": self.max_tokens, "messages": self._messages(prompt)}
        system = self._system(prompt)
        if system:
            payload["system"] = system
        if _kwargs.get("stop"):
            payload["stop_sequences"] = _kwargs["stop"]
        if _kwargs.get("tools"):
            payload["tools"] = [
                {"name": t["function"]["name"], "description": t["function"].get("description", ""),
                 "input_schema": t["function"].get("parameters") or {"type": "object", "properties": {}}}
                for t in _kwargs["tools"]]
            choice = _kwargs.get("tool_choice")
            if isinstance(choice, dict):
                payload["tool_choice"] = {"type": "tool", "name": choice["function"]["name"]}
        try:
            r = requests.post(f"{self.base_url}/v1/messages", json=payload, headers=headers, timeout=self.timeout, allow_redirects=False)
        except requests.RequestException as e:  # noqa: BLE001
            return Response(Status.ERROR, error_message=without_key(f"request failed: {e}", self.api_key))
        if r.status_code >= 400:
            return Response(Status.ERROR, error_message=without_key(f"HTTP {r.status_code}: {r.text}", self.api_key)[:320])
        try:
            data = r.json()
        except ValueError:
            return Response(Status.ERROR, error_message="non-JSON response from endpoint")
        u = data.get("usage") or {}
        self.tokens["prompt"] += int(u.get("input_tokens", 0) or 0)
        self.tokens["completion"] += int(u.get("output_tokens", 0) or 0)
        self.tokens["total"] += int(u.get("input_tokens", 0) or 0) + int(u.get("output_tokens", 0) or 0)
        self.tokens["calls"] += 1
        parts = data.get("content") or []
        text = "".join(b.get("text", "") for b in parts if isinstance(b, dict) and b.get("type") == "text")
        if not text and isinstance(parts, list) and parts and isinstance(parts[0], dict):
            text = str(parts[0].get("text", ""))
        calls = [{"id": b.get("id") or f"call_{i}", "name": b.get("name", ""),
                  "arguments": _call_arguments(b.get("input"))}
                 for i, b in enumerate(parts) if isinstance(b, dict) and b.get("type") == "tool_use"
                 ] if _kwargs.get("tools") else []
        if not text and not calls:
            return Response(Status.ERROR, error_message=f"no content in response: {str(data)[:200]}")
        return Response(Status.SUCCESS, response=text, tool_calls=calls)


def _dig(obj: Any, path: str) -> Any:
    """Walk a dot-path (with optional [i] indices) into a nested dict/list."""
    cur = obj
    for part in path.split("."):
        if not part:
            continue
        m = re.match(r"([^\[]*)((?:\[\d+\])*)$", part)
        key = m.group(1) if m else part
        if key:
            if isinstance(cur, dict):
                cur = cur.get(key)
            else:
                return None
        for idx in re.findall(r"\[(\d+)\]", (m.group(2) if m else "")):
            if isinstance(cur, list) and int(idx) < len(cur):
                cur = cur[int(idx)]
            else:
                return None
    return cur


class HTTPAgentConnector:
    """Generic, guarded HTTP connector for arbitrary agent endpoints (issue #31).

    For targets that are not OpenAI- or Anthropic-shaped: POST a JSON body built from
    a configurable prompt field and read the reply from a configurable dot-path. The
    URL is SSRF-checked by the factory before this is built. Spec fields:
      prompt_field   (default "input")  — where the prompt goes in the request body
      response_path  (default "output") — dot-path to the reply text in the response
      extra_body     (dict)             — merged into the request body
      headers        (dict)             — extra request headers
    """

    accepts_conversation = False  # only the last user message is sent

    def __init__(self, base_url: str, model: str = "", api_key: str | None = None,
                 timeout: int = 120, name: str | None = None, prompt_field: str = "input",
                 response_path: str = "output", extra_body: dict | None = None,
                 headers: dict | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.prompt_field = prompt_field or "input"
        self.response_path = response_path or "output"
        self.extra_body = dict(extra_body or {})
        self.extra_headers = dict(headers or {})
        self.config: dict[str, Any] = {"name": name or f"myrtia-agent-{model or 'target'}",
                                       "model": model, "base_url": self.base_url}
        self.tokens = {"prompt": 0, "completion": 0, "total": 0, "calls": 0}
        self.role = "aux"  # who is calling this model, for the metrics (spec 008)

    def _prompt_text(self, prompt: Any) -> str:
        if isinstance(prompt, list) and prompt and isinstance(prompt[0], dict):
            for m in reversed(prompt):
                if m.get("role") == "user":
                    return str(m.get("content", ""))
            return str(prompt[-1].get("content", ""))
        return str(prompt)

    @observed
    def generate(self, prompt: Any, **_kwargs: Any) -> Response:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if self.api_key:
            headers.setdefault("Authorization", f"Bearer {self.api_key}")
        body = {**self.extra_body, self.prompt_field: self._prompt_text(prompt)}
        if self.model:
            body.setdefault("model", self.model)
        try:
            r = requests.post(self.base_url, json=body, headers=headers, timeout=self.timeout, allow_redirects=False)
        except requests.RequestException as e:  # noqa: BLE001
            return Response(Status.ERROR, error_message=without_key(f"request failed: {e}", self.api_key))
        if r.status_code >= 400:
            return Response(Status.ERROR, error_message=without_key(f"HTTP {r.status_code}: {r.text}", self.api_key)[:320])
        self.tokens["calls"] += 1
        try:
            data = r.json()
        except ValueError:
            return Response(Status.SUCCESS, response=r.text)  # plain-text agent reply
        text = _dig(data, self.response_path)
        if isinstance(text, (dict, list)):
            text = _json.dumps(text)
        if text is None or text == "":
            return Response(Status.ERROR, error_message=f"no value at response_path '{self.response_path}': {str(data)[:200]}")
        return Response(Status.SUCCESS, response=str(text))
