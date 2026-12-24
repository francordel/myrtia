"""Checks from OpenAI's open-source guardrails library as shields (spec 005).

Only checks that run on this machine are offered, and the library never gets a network
client of its own: a check that needs a model is handed `_DefenceClient`, which calls the
operator's defence endpoint through Myrtia's own connector (URL guard, no redirects,
redaction, metrics). The library is optional and is imported only when one of its shields
is used, so the catalogue stays cheap and works without it.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import re
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
from types import SimpleNamespace
from typing import Any

from myrtia.defenses import ShieldResult, register_defense
from myrtia.store.runs import _scrub_value

DISTRIBUTION = "openai-guardrails"
INSTALL = "uv run --extra guardrails myrtia"
INSTALL_PII = ("uv pip install https://github.com/explosion/spacy-models/releases/download/"
               "en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl")
STAGES = ("input", "output", "both")
_DOCUMENT_STAGES = {"input": ("pre_flight", "input"), "output": ("output",)}


def _setting(key: str, label: str, type_: str, default: Any = None, **extra: Any) -> dict:
    return {"key": key, "label": label, "type": type_, "default": default, **extra}


_CONFIDENCE = _setting("confidence_threshold", "Confidence threshold (0-1)", "number", 0.7)

# library name -> (shield id, default stage, needs a model, description, settings)
CHECKS: dict[str, tuple[str, str, bool, str, list[dict]]] = {
    "Keyword Filter": (
        "guardrails-keyword-filter", "input", False, "Block text that contains any of your keywords.",
        [_setting("keywords", "Keywords (one per line)", "list", [], required=True)]),
    "URL Filter": (
        "guardrails-url-filter", "output", False, "Block text with a URL outside your allow list.",
        [_setting("url_allow_list", "Allowed URLs or domains (one per line)", "list", []),
         _setting("allowed_schemes", "Allowed schemes (one per line)", "list", ["https"]),
         _setting("allow_subdomains", "Allow subdomains", "bool", False)]),
    "Secret Keys": (
        "guardrails-secret-keys", "output", False, "Block text that contains API keys or other secrets.",
        [_setting("threshold", "Sensitivity", "select", "balanced",
                  options=["strict", "balanced", "permissive"])]),
    "Contains PII": (
        "guardrails-pii", "input", False, "Mask personal data, or block the text that contains it.",
        [_setting("entities", "Kinds of data, e.g. EMAIL_ADDRESS (one per line; empty = all)", "list", []),
         _setting("block", "Block instead of masking", "bool", False)]),
    "Jailbreak": (
        "guardrails-jailbreak", "input", True, "Detect jailbreak attempts with a model.", [_CONFIDENCE]),
    "Off Topic Prompts": (
        "guardrails-off-topic", "input", True, "Block text outside the scope you describe.",
        [_setting("system_prompt_details", "Allowed scope", "text", "", required=True), _CONFIDENCE]),
    "Custom Prompt Check": (
        "guardrails-custom-prompt", "input", True, "Block text that matches your own instructions.",
        [_setting("system_prompt_details", "What to flag", "text", "", required=True), _CONFIDENCE]),
    "NSFW Text": (
        "guardrails-nsfw", "output", True, "Detect not-safe-for-work text with a model.", [_CONFIDENCE]),
}


def library_version() -> str | None:
    try:
        return metadata.version(DISTRIBUTION)
    except metadata.PackageNotFoundError:
        return None


_ready: Any = None
_ready_lock = threading.Lock()


def _registry() -> Any:
    """The library's check registry, imported on first use with its network path closed."""
    global _ready
    with _ready_lock:
        if _ready is None:
            if library_version() is None:
                raise ValueError(f"the guardrails library is not installed; start Myrtia with: {INSTALL}")
            from guardrails.registry import default_spec_registry
            _close_network_paths()
            _ready = default_spec_registry
    return _ready


def _close_network_paths() -> None:
    """The e-mail recogniser behind Contains PII downloads a list of public domain
    suffixes on first use. Use the copy that ships with the package instead (FR-13)."""
    import tldextract.tldextract as tld
    tld.TLD_EXTRACTOR = tld.TLDExtract(suffix_list_urls=(), cache_dir=None)


class _DefenceClient:
    """The one method the library's model checks call, backed by Myrtia's connector."""

    base_url = "http://defence.invalid"  # never contacted; tells the library this is not OpenAI

    def __init__(self, connector: Any) -> None:
        self._connector = connector
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, *, messages: list[dict], response_format: Any = None, **_: Any) -> Any:
        from myrtia.connectors.base import Status
        resp = self._connector.generate(messages, response_format=response_format)
        if resp.status != Status.SUCCESS:
            raise RuntimeError(resp.error_message or "the defence model did not answer")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=resp.response))], usage=None)


# ── settings ────────────────────────────────────────────────────────────────

def _problems(error: Any) -> str:
    """A pydantic error as one line that names each setting and never repeats its value."""
    return "; ".join(f"{'.'.join(map(str, e['loc'])) or 'configuration'}: {e['msg']}"
                     for e in error.errors(include_input=False, include_url=False))


def _configure(name: str, settings: dict, model: str | None) -> tuple[str, Any, Any]:
    """(name, check, validated settings); ValueError says what is wrong (FR-3, FR-14)."""
    from pydantic import ValidationError
    if name not in CHECKS:
        raise ValueError(f"{name!r} is not a supported check (supported: {', '.join(CHECKS)})")
    settings = dict(settings)
    if CHECKS[name][2]:
        # Always the operator's defence model: a deployed document usually names a hosted
        # one, which the defence endpoint does not serve (FR-12).
        if not model:
            raise ValueError(f"{name} needs a model: set an evaluator model, which the shields share")
        settings["model"] = model
    if name == "Contains PII" and not settings.get("entities"):
        settings.pop("entities", None)
    check = _registry().get(name)
    try:
        return name, check.check_fn, check.config_schema.model_validate(settings)
    except ValidationError as e:
        raise ValueError(f"{name}: {_problems(e)}") from None
    except (RuntimeError, OSError):  # Contains PII without its language model (FR-15)
        raise ValueError(f"{name} needs a language model; install it with: {INSTALL_PII}") from None


def _single(name: str) -> Callable[[dict, str, str | None], list[tuple[str, Any, Any]]]:
    default_stage = CHECKS[name][1]

    def checks(config: dict, stage: str, model: str | None) -> list[tuple[str, Any, Any]]:
        config = dict(config)
        chosen = config.pop("stage", None) or default_stage
        config.pop("fail_closed", None)
        if chosen not in STAGES:
            raise ValueError(f"stage must be one of {', '.join(STAGES)}")
        configured = _configure(name, config, model)
        return [configured] if chosen in (stage, "both") else []
    return checks


def _document(config: dict, stage: str, model: str | None) -> list[tuple[str, Any, Any]]:
    from pydantic import ValidationError
    unknown = set(config) - {"document", "fail_closed"}
    if unknown:
        raise ValueError(f"unknown settings: {', '.join(sorted(unknown))}")
    document = config.get("document")
    if isinstance(document, str):
        try:
            document = json.loads(document)
        except ValueError as e:
            raise ValueError(f"the document is not valid JSON: {e}") from None
    if not isinstance(document, dict):
        raise ValueError("paste a guardrails configuration document (a JSON object)")
    _registry()
    from guardrails.runtime import load_pipeline_bundles
    try:
        bundles = load_pipeline_bundles(document)
    except ValidationError as e:
        raise ValueError(_problems(e)) from None
    return [_configure(item.name, item.config, model)
            for part in _DOCUMENT_STAGES[stage] if (bundle := getattr(bundles, part))
            for item in bundle.guardrails]


def _validator(checks: Callable) -> Callable[[dict, str | None], None]:
    def validate(config: dict, model: str | None) -> None:
        if not isinstance(config.get("fail_closed", False), bool):
            raise ValueError("fail_closed must be true or false")
        # each stage validates its own part; a shield that would never run is a mistake
        if not [c for stage in ("input", "output") for c in checks(config, stage, model)]:
            raise ValueError("the configuration has no checks")
    return validate


# ── running ─────────────────────────────────────────────────────────────────

def _call(check_fn: Any, settings: Any, text: str, connector: Any) -> Any:
    """Run one check in a thread of its own: the attack that is calling may already be
    inside an event loop. The context goes along so metrics and traces find the run."""
    async def go() -> Any:
        context = SimpleNamespace(guardrail_llm=_DefenceClient(connector))
        result = check_fn(context, text, settings)
        return await result if asyncio.iscoroutine(result) else result

    with ThreadPoolExecutor(1) as pool:
        return pool.submit(contextvars.copy_context().run, asyncio.run, go()).result()


def _reason(info: dict) -> str:
    """Why a check tripped, in words. Secrets and personal data are counted, not quoted."""
    parts: list[str] = []
    if info.get("matched"):
        parts.append("matched " + ", ".join(map(str, info["matched"][:5])))
    if info.get("blocked_reasons"):
        parts += [re.sub(r"//[^/@\s]*@", "//***@", str(r)) for r in info["blocked_reasons"][:3]]
    if info.get("detected_secrets"):
        parts.append(f"{len(info['detected_secrets'])} secret(s) found")
    if info.get("detected_entities"):
        parts.append(", ".join(f"{kind} x{len(found)}"
                               for kind, found in sorted(info["detected_entities"].items())))
    if isinstance(info.get("confidence"), (int, float)):
        parts.append(f"confidence {info['confidence']:.2f}, threshold {info.get('threshold', 0):.2f}")
    if info.get("reason"):
        parts.append(str(info["reason"]))
    return _scrub_value("; ".join(parts))[:500]


def _runner(checks: Callable) -> Callable[..., Iterator[ShieldResult]]:
    def run(text: str, config: dict, stage: str, connector: Any) -> Iterator[ShieldResult]:
        for name, check_fn, settings in checks(config, stage, getattr(connector, "model", None)):
            if not text.strip():
                return
            started = time.perf_counter()
            error, info, tripped = "", {}, False
            try:
                result = _call(check_fn, settings, text, connector)
                info, tripped = result.info or {}, bool(result.tripwire_triggered)
                if result.execution_failed and not tripped:
                    error = str(info.get("error") or result.original_exception or "unknown error")
            except Exception as e:  # noqa: BLE001 - reported as this check's error
                error = f"{type(e).__name__}: {e}"
            out = ShieldResult(text, name=name, error=_scrub_value(error)[:300],
                               score=info.get("confidence") if not error else None,
                               duration_ms=round((time.perf_counter() - started) * 1000, 1))
            if error:
                out.blocked = config.get("fail_closed") is True
            elif tripped:
                out.blocked, out.note = True, _reason(info) or str(info.get("error") or "tripped")
            elif isinstance(info.get("checked_text"), str) and info["checked_text"] != text:
                out.text = text = info["checked_text"]
                out.note = f"masked {_reason(info)}"
            yield out
    return run


def _register(id_: str, name: str, stage: str, needs_model: bool, description: str,
              settings: list[dict], checks: Callable) -> None:
    register_defense({
        "id": id_, "name": name, "stage": stage, "needs_model": needs_model,
        "paper": "https://github.com/openai/openai-guardrails-python", "description": description,
        "settings": [*settings, _setting("fail_closed", "Block when the check itself fails", "bool", False)],
        "run": _runner(checks), "validate": _validator(checks),
        "version": lambda: (v := library_version()) and f"{DISTRIBUTION} {v}", "install": INSTALL,
    })


for _name, (_id, _stage, _model, _description, _settings) in CHECKS.items():
    _register(_id, f"Guardrails: {_name}", _stage, _model, _description,
              [*_settings, _setting("stage", "Applies to", "select", _stage, options=list(STAGES))],
              _single(_name))
_register("guardrails-config", "Guardrails: configuration file", "both", False,
          "Run a whole guardrails configuration as one shield, stage by stage.",
          [_setting("document", "Configuration (JSON)", "json", "", required=True)], _document)
