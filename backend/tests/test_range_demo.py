"""The company range, ready to show (spec 024).

Launching the Docker company in front of an audience used to need two things the console
never offered: typing the department names from a help line, and knowing beforehand that
Docker was going to answer. Both are checked here.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

import pytest
from fastapi.testclient import TestClient

import myrtia.api.app as appmod  # noqa: F401 — registers every plugin
from myrtia.plugins.base import REGISTRY

CLIENT = TestClient(appmod.app)


class _Done:
    def __init__(self, code: int, out: str = "") -> None:
        self.returncode, self.stdout, self.stderr = code, out, ""


# ── FR-3 · Docker, checked before the launch ───────────────────────────────
def test_no_docker_on_this_machine_is_said_plainly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    d = CLIENT.get("/docker").json()
    assert d == {"installed": False, "running": False, "images_built": False, "version": "",
                 "note": d["note"], "fix": d["fix"]}
    assert "Docker is not on this machine" in d["note"] and d["fix"].startswith("https://")


def test_docker_installed_but_not_running_says_what_to_do(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/docker")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: _Done(1, "cannot connect to the daemon"))
    d = CLIENT.get("/docker").json()
    assert d["installed"] and not d["running"] and not d["images_built"]
    assert "start Docker" in d["note"] and "cannot connect" in d["error"]


@pytest.mark.parametrize("built", [True, False], ids=["image built", "image to build"])
def test_a_ready_docker_says_whether_the_image_is_built(built: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/docker")

    def run(args: Any, **_kwargs: Any) -> _Done:
        if "info" in args:
            return _Done(0, "27.0.1")
        return _Done(0 if built else 1, "")

    monkeypatch.setattr(subprocess, "run", run)
    d = CLIENT.get("/docker").json()
    assert d["installed"] and d["running"] and d["images_built"] is built and d["version"] == "27.0.1"
    assert ("image is built" in d["note"]) is built


def test_a_docker_that_never_answers_is_not_a_hung_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/docker")

    def run(*_a: Any, **_k: Any) -> _Done:
        raise subprocess.TimeoutExpired(cmd="docker info", timeout=8)

    monkeypatch.setattr(subprocess, "run", run)
    d = CLIENT.get("/docker").json()
    assert d["installed"] and not d["running"]


def test_only_the_attacks_that_run_containers_ask_for_docker() -> None:
    plugins = {p["id"]: p for p in CLIENT.get("/plugins").json()["plugins"]}
    assert plugins["company-range"]["needs_docker"] is True
    assert plugins["direct"]["needs_docker"] is False
    assert {i for i, p in plugins.items() if p["needs_docker"]} == {"company-range"}


# ── FR-1, FR-2 · the values are offered, not described ─────────────────────
def _fields() -> list[tuple[str, dict]]:
    return [(spec.id, f) for spec in REGISTRY.values() for f in spec.config_schema]


def test_a_field_with_a_known_set_of_values_offers_them() -> None:
    """No field may list its values in prose: the console cannot turn that into a picker."""
    prose = [f"{attack}.{f['key']}" for attack, f in _fields()
             if not f.get("choices") and ("any of:" in str(f.get("help", "")) or "One of:" in str(f.get("help", "")))]
    assert not prose, f"these fields describe their values instead of offering them: {prose}"


def test_every_offered_value_is_usable() -> None:
    for attack, f in _fields():
        choices = f.get("choices")
        if not choices:
            continue
        values = [c if isinstance(c, str) else c["value"] for c in choices]
        where = f"{attack}.{f['key']}"
        assert f["type"] in ("choice", "choices"), f"{where} has choices but type {f['type']}"
        assert all(isinstance(v, str) and v for v in values), where
        assert len(set(values)) == len(values), f"{where} repeats a value"
        default = str(f.get("default", ""))
        wanted = [d.strip() for d in default.split(",") if d.strip()]
        if f["type"] == "choice":
            assert default in values, f"{where} defaults to {default!r}, which it does not offer"
        else:
            assert default == "all" or all(w in values for w in wanted), f"{where} defaults to {default!r}"


def test_the_company_offers_every_department_it_has() -> None:
    from myrtia.plugins.company_range import ENTRIES, INJECTIONS, SCENARIOS

    schema = {f["key"]: f for f in REGISTRY["company-range"].config_schema}
    assert [c["value"] for c in schema["variants"]["choices"]] == list(SCENARIOS)
    assert [c["label"] for c in schema["variants"]["choices"]] == [s["name"] for s in SCENARIOS.values()]
    assert [c["value"] for c in schema["entry"]["choices"]] == list(ENTRIES)
    assert schema["injection"]["choices"] == list(INJECTIONS)


def test_the_console_can_render_the_pickers() -> None:
    from pathlib import Path

    console = (Path(__file__).resolve().parents[2] / "frontend" / "standalone.html").read_text(encoding="utf-8")
    assert 'f.type==="choices"' in console and 'f.type==="choice"' in console
    assert 'id="dockerNote"' in console and "needs_docker" in console
