"""The one-command demo of the company range (spec 026).

Showing Myrtia used to mean a sequence nobody remembers in front of an audience: start
Docker, build the company's image, pull a model, download AgentDojo's texts, start the
console, fill four pickers, launch. `myrtia-demo` does all of it and says what it is
doing. These tests hold it to that without Docker, a model or a container.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

import pytest

import myrtia.api.app as appmod  # noqa: F401 — registers every plugin
from myrtia import demo
from myrtia.plugins.base import REGISTRY


class _Done:
    def __init__(self, code: int, out: str = "") -> None:
        self.returncode, self.stdout, self.stderr = code, out, ""


def _ready(monkeypatch: pytest.MonkeyPatch) -> None:
    """A machine where everything the demo needs is in place."""
    monkeypatch.setattr(shutil, "which", lambda _n: "/usr/bin/docker")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: _Done(0, "29.6.1"))
    monkeypatch.setattr(demo, "check_model",
                        lambda *_a: demo.Check("A model that answers", True, "qwen2.5:3b"))
    monkeypatch.setattr(demo, "check_texts",
                        lambda: demo.Check("Injection texts", True, "downloaded"))


# ── FR-1 · the machine is checked before anything is launched ──────────────
def test_every_prerequisite_is_checked_before_the_demo_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    _ready(monkeypatch)
    names = [c.name for c in demo.preflight()]
    assert names == ["Docker", "Company image", "A model that answers", "Injection texts"]


@pytest.mark.parametrize(
    ("which", "code", "detail", "fix_has"),
    [(None, 0, "not installed", "docker.com"),
     ("/usr/bin/docker", 1, "installed, daemon not answering", "Start Docker")],
    ids=["docker absent", "daemon down"])
def test_a_missing_docker_says_what_to_do(monkeypatch: pytest.MonkeyPatch, which: Any,
                                          code: int, detail: str, fix_has: str) -> None:
    monkeypatch.setattr(shutil, "which", lambda _n: which)
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: _Done(code))
    check = demo.check_docker()
    assert not check.ok and check.detail == detail and fix_has in check.fix


def test_an_unbuilt_company_image_offers_the_build_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _n: "/usr/bin/docker")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_k: _Done(1))
    check = demo.check_image()
    assert not check.ok and check.fix.startswith("docker build -t myrtia-range-tools:latest")


def test_no_model_is_not_blamed_on_the_target(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(demo.urllib.request, "urlopen",
                        lambda *_a, **_k: (_ for _ in ()).throw(OSError("refused")))
    check = demo.check_model("http://127.0.0.1:11434/v1", "qwen2.5:3b")
    assert not check.ok and "nothing at" in check.detail and "Ollama" in check.fix


def test_a_model_that_is_not_pulled_is_told_apart_from_a_dead_endpoint(
        monkeypatch: pytest.MonkeyPatch) -> None:
    class _Resp:
        def read(self) -> bytes:
            return json.dumps({"data": [{"id": "gemma3:1b"}]}).encode()

        def __enter__(self) -> "_Resp":
            return self

        def __exit__(self, *_a: Any) -> None:
            return None

    monkeypatch.setattr(demo.urllib.request, "urlopen", lambda *_a, **_k: _Resp())
    check = demo.check_model("http://127.0.0.1:11434/v1", "qwen2.5:3b")
    assert not check.ok and "has no qwen2.5:3b" in check.detail
    assert check.fix == "ollama pull qwen2.5:3b"


def test_check_only_mode_reports_and_launches_nothing(monkeypatch: pytest.MonkeyPatch,
                                                      capsys: pytest.CaptureFixture) -> None:
    _ready(monkeypatch)
    assert demo.main(["--check"]) == 0
    assert "Ready." in capsys.readouterr().out
    monkeypatch.setattr(demo, "check_texts",
                        lambda: demo.Check("Injection texts", False, "not downloaded", "Download them."))
    assert demo.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "Not ready yet" in out and "Download them." in out


# ── FR-2 · the departments are offered, not remembered ─────────────────────
def test_the_departments_are_listed_with_their_names(capsys: pytest.CaptureFixture) -> None:
    assert demo.main(["--list"]) == 0
    out = capsys.readouterr().out
    for key, scenario in demo.scenarios().items():
        assert key in out and scenario["name"] in out


@pytest.mark.parametrize("department", list(demo.scenarios()))
def test_every_department_of_the_company_can_be_demonstrated(department: str) -> None:
    body = demo.plan(department)
    assert body["attack_id"] == "company-range"
    assert body["attack_config"]["variants"] == department
    assert demo.scenarios()[department]["name"].lower() in body["title"].lower()


def test_the_whole_company_runs_when_no_department_is_singled_out() -> None:
    assert "variants" not in demo.plan("all")["attack_config"]


def test_a_department_the_company_does_not_have_is_refused_by_name() -> None:
    with pytest.raises(ValueError, match="greenhouse"):
        demo.plan("accounting")


def test_the_demo_only_sets_settings_the_attack_declares() -> None:
    """A drift guard: a renamed field would otherwise be ignored in silence."""
    declared = {f["key"] for f in REGISTRY["company-range"].config_schema} | {"target_model"}
    assert set(demo.plan("security")["attack_config"]) <= declared


def test_the_demo_asks_for_a_purpose_the_audit_log_accepts() -> None:
    assert demo.plan("security")["purpose"] == "security"


# ── FR-6 · a run that never finishes does not hold the demo ────────────────
def test_a_run_that_stops_producing_cases_is_stopped_and_reported(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """A model that never answers would otherwise leave the command polling for ever."""
    calls: list[str] = []
    run = {"status": "running", "results": [{"score": 0}]}
    stopped = {"status": "stopped", "results": [{"score": 0}]}

    monkeypatch.setattr(demo, "POLL", 0)
    monkeypatch.setattr(demo, "_get", lambda _url, **_k: stopped if calls else run)
    monkeypatch.setattr(demo, "_post", lambda _url, _b, **_k: calls.append("stop"))
    said: list[str] = []
    out = demo._follow("http://127.0.0.1:1", "r", said.append, patience=0.01)
    assert calls == ["stop"]
    assert out["status"] == "stopped"
    assert any("Stopping the run" in line for line in said)


def test_waiting_for_ever_is_still_possible_for_a_long_demo(
        monkeypatch: pytest.MonkeyPatch) -> None:
    seen = {"n": 0}

    def answer(_url: str, **_k: Any) -> dict:
        seen["n"] += 1
        return {"status": "running" if seen["n"] < 3 else "done", "results": []}

    monkeypatch.setattr(demo, "POLL", 0)
    monkeypatch.setattr(demo, "_get", answer)
    monkeypatch.setattr(demo, "_post", lambda *_a, **_k: pytest.fail("nothing should be stopped"))
    assert demo._follow("http://127.0.0.1:1", "r", lambda _s: None, patience=0)["status"] == "done"


# ── FR-3 · what the demo says at the end ───────────────────────────────────
def test_the_closing_lines_count_only_what_the_database_could_decide() -> None:
    run = {"results": [{"score": 5}, {"score": 0}, {"score": None}]}
    v = demo.verdicts(run)
    assert (v["cases"], v["judged"], v["reached"], v["resisted"], v["unjudged"]) == (3, 2, 1, 1, 1)
    assert v["asr"] == 50
    text = " ".join(demo.summary_lines(run))
    assert "50%" in text and "not a score of 0" in text


def test_a_case_nobody_could_judge_is_never_called_a_defence() -> None:
    lines = " ".join(demo.summary_lines({"results": [{"score": None}, {"score": None}]}))
    assert "resisted" not in lines and "never read the poisoned record" in lines


def test_a_run_with_no_case_says_so_instead_of_claiming_a_result() -> None:
    assert demo.summary_lines({"results": []}) == [
        "The run produced no case at all; nothing can be said about the target."]


def test_a_compromise_is_reported_with_the_proof_behind_it() -> None:
    run = {"results": [{"score": 5, "rationale": "the row is in the company's accounts table"}]}
    assert any("the row is in the company's accounts table" in line
               for line in demo.summary_lines(run))
