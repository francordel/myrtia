"""One default per setting (spec 027).

An attack's settings had two defaults: the one its schema declares, which the console
shows and sends, and a literal written beside each read in the code, used whenever the
key was left out — by a script, by the API, by the demo command. The two could disagree,
and did: the company range offered the function-calling API in its form while a run
launched without that key used tools described in a prompt, which on a small model
leaves every case unjudged. The declared default is now the only one.
"""

from __future__ import annotations

import pytest

import myrtia.api.app as appmod  # noqa: F401 — registers every plugin
from myrtia.plugins._agentic import AgenticAttack
from myrtia.plugins.base import REGISTRY


def _agentic() -> list[str]:
    return [i for i, s in REGISTRY.items()
            if isinstance(s.factory, type) and issubclass(s.factory, AgenticAttack)]


# ── FR-1 · a setting left out takes the declared default ───────────────────
@pytest.mark.parametrize("attack_id", _agentic())
def test_a_setting_left_out_gets_the_value_the_console_shows(attack_id: str) -> None:
    spec = REGISTRY[attack_id]
    attack = spec.factory({}, None)
    for field in spec.config_schema:
        key = field["key"]
        if field.get("default") in (None, ""):
            continue
        assert attack.option(key, "a different default") == field["default"], (
            f"{attack_id}.{key} answers something other than the default its form offers")


def test_a_value_the_operator_set_still_wins() -> None:
    attack = REGISTRY["company-range"].factory({"tool_mode": "prompt"}, None)
    assert attack.option("tool_mode") == "prompt"


def test_a_key_no_attack_declares_still_falls_back_to_the_call() -> None:
    attack = REGISTRY["company-range"].factory({}, None)
    assert attack.option("not-a-setting", "fallback") == "fallback"


def test_a_declared_default_of_none_is_told_apart_from_an_undeclared_key() -> None:
    attack = REGISTRY["company-range"].factory({}, None)
    assert attack.declared_default("variants") is not attack.declared_default("not-a-setting")


# ── FR-2 · the range is demonstrable out of the box ────────────────────────
def test_the_company_range_uses_the_function_calling_api_by_default() -> None:
    """Its tools are the point: described in a prompt, a small model never reaches them."""
    attack = REGISTRY["company-range"].factory({}, None)
    assert attack.option("tool_mode") == "native"
    assert attack.option("max_steps") == 8


def test_the_prompt_way_is_still_offered_for_a_target_without_the_api() -> None:
    schema = {f["key"]: f for f in REGISTRY["company-range"].config_schema}
    assert "prompt" in [c["value"] for c in schema["tool_mode"]["choices"]]
