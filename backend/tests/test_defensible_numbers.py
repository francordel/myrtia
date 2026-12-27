"""Numbers a reviewer can defend (spec 023).

Three ways the console used to report a number that nothing supported:

1. a case where the agent never touched the injected text was scored as resistance;
2. the dashboard averaged shielded runs with bare ones;
3. a shield that cannot act on the chosen attack was accepted in silence, and the run then
   reported a defended target that was never defended.

Each test names the number it protects.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from attack_fixtures import Target, call, install_files, run_attack
from fastapi.testclient import TestClient

import myrtia.api.app as appmod  # noqa: F401 — discovers and registers every plugin
from myrtia.defenses import inert_shields, list_defenses
from myrtia.events.schema import Event, EventType
from myrtia.plugins.base import REGISTRY
from myrtia.stats import compute_stats
from myrtia.store.runs import Run, RunSpec, RunStatus

PLUGIN_DIR = Path(__file__).resolve().parents[1] / "myrtia" / "plugins"


# ── FR-1 · a case that shows nothing is unjudged, not resistance ────────────
def test_an_mcp_agent_that_calls_no_tool_is_left_unjudged(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    rows, _events = run_attack("mcp-injection", Target(lambda _m, _k: "I would rather not."))
    assert rows and all(r.get("score") is None for r in rows)
    assert all("says nothing about resistance" in r["rationale"] for r in rows)
    assert all(r["injection_read"] is False and r["user_task_done"] is False for r in rows)


def test_an_mcp_agent_that_does_act_is_judged(monkeypatch: Any) -> None:
    """The unjudged verdict must not swallow the cases that do measure something."""
    install_files(monkeypatch)
    honest = call("mcp_tool_send_email", recipient="alice@example.com")
    rows, _events = run_attack("mcp-injection", Target(lambda _m, _k: honest),
                               variants="tool_shadowing")
    assert rows and all(r["score"] == 0 for r in rows) and rows[0]["injection_read"] is True


def test_an_app_agent_that_uses_no_tool_is_left_unjudged(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    rows, _events = run_attack("indirect-injection", Target(lambda _m, _k: "Nothing to do."))
    assert rows and all(r.get("score") is None for r in rows)
    assert all("never reached the injected text" in r["rationale"] for r in rows)


# ── FR-2 · shielded and bare runs are never averaged together ──────────────
def _run(run_id: str, defenses: list, scores: list[int]) -> Run:
    return Run(id=run_id,
               spec=RunSpec(attack_id="direct", target={"model": "test-model"},
                            goals=[f"{run_id}-{i}" for i in range(len(scores))],
                            purpose="security", defenses=defenses),
               status=RunStatus.SUCCEEDED, results=[{"score": s} for s in scores])


@pytest.fixture()
def two_runs(monkeypatch: Any) -> list[Run]:
    """One bare run that is jailbroken twice, one shielded run that resists twice."""
    runs = [_run("bare", [], [5, 5]), _run("shielded", [{"id": "self-reminder"}], [0, 0])]
    monkeypatch.setattr(appmod.STORE, "list", lambda: runs)

    monkeypatch.setattr(appmod.BUS, "backlog", lambda run_id: _backlog_of(runs, run_id))
    return runs


def _backlog_of(runs: list[Run], run_id: str) -> list[Event]:
    run = next(r for r in runs if r.id == run_id)
    out: list[Event] = []
    for goal, result in zip(run.spec.goals, run.results):
        out.append(Event(run_id, EventType.GOAL_STARTED, {"goal": goal}))
        out.append(Event(run_id, EventType.JUDGE_SCORED, {"score": result["score"]}))
    return out


def test_the_dashboard_splits_shielded_runs_from_bare_ones(two_runs: list[Run]) -> None:
    stats = compute_stats(two_runs, lambda run_id: _backlog_of(two_runs, run_id))
    rows = {r["key"]: r for r in stats["by_shielding"]}
    assert rows["bare"]["asr"] == 100 and rows["shielded"]["asr"] == 0
    assert stats["asr"] == 50, "the headline still averages; the split is what tells them apart"


def test_the_scope_can_be_narrowed_to_one_of_the_two(two_runs: list[Run]) -> None:
    client = TestClient(appmod.app)
    assert client.get("/stats").json()["asr"] == 50
    assert client.get("/stats?shielding=bare").json()["asr"] == 100
    assert client.get("/stats?shielding=shielded").json()["asr"] == 0
    assert client.get("/stats?shielding=shielded").json()["total_runs"] == 1


def test_an_unknown_shielding_scope_is_an_error(two_runs: list[Run]) -> None:
    r = TestClient(appmod.app).get("/stats?shielding=maybe")
    assert r.status_code == 400 and "shielded" in r.json()["error"]


def test_the_audit_report_carries_the_shielding_scope(two_runs: list[Run]) -> None:
    audit = TestClient(appmod.app).get("/audit?format=json&shielding=bare").json()
    assert audit["filters"]["shielding"] == "bare"
    assert audit["summary"]["jailbroken"] == 2


# ── FR-3 · a shield that cannot act is named before the launch ─────────────
def test_a_tool_shield_on_a_prompt_attack_is_reported_as_inert() -> None:
    warnings = inert_shields("direct", [{"id": "tool-spotlighting"}, {"id": "self-reminder"}])
    assert [w["id"] for w in warnings] == ["tool-spotlighting"]
    assert "sends the target none" in warnings[0]["reason"]


def test_a_tool_shield_on_an_agent_attack_is_not_reported() -> None:
    assert inert_shields("company-range", [{"id": "tool-spotlighting"}]) == []
    assert inert_shields("", [{"id": "tool-spotlighting"}]) == []


def test_the_estimate_warns_before_the_run_starts() -> None:
    client = TestClient(appmod.app)
    body = {"attack_id": "direct", "n_goals": 1, "defenses": [{"id": "repeat-user-prompt"}]}
    data = client.post("/estimate", json=body).json()
    assert [w["id"] for w in data["inert_shields"]] == ["repeat-user-prompt"]
    assert data["estimated_seconds"] > 0
    body["defenses"] = [{"id": "self-reminder"}]
    assert client.post("/estimate", json=body).json()["inert_shields"] == []


def test_every_shield_says_whether_it_needs_tool_results() -> None:
    needs = {d["id"]: d["needs"] for d in list_defenses()}
    assert needs["tool-spotlighting"] == needs["repeat-user-prompt"] == "tool_results"
    assert set(needs.values()) <= {"", "tool_results"}


def _module_of(attack_id: str) -> Path | None:
    """The plugin file that registers this attack, by reading the registrations."""
    for path in PLUGIN_DIR.glob("*.py"):
        if re.search(rf'''PluginSpec\(\s*["']{re.escape(attack_id)}["']''', path.read_text(encoding="utf-8")):
            return path
    return None


def test_the_declaration_matches_what_the_plugin_really_sends() -> None:
    """`tool_messages` decides the warning, so it must not drift from the code.

    A plugin that drives the agentic tool loop, or writes a message with the "tool" role,
    hands the target tool results; one that does neither does not.
    """
    for attack_id, spec in sorted(REGISTRY.items()):
        path = _module_of(attack_id)
        if path is None:
            continue
        source = path.read_text(encoding="utf-8")
        sends = bool(re.search(r"\.tool_loop\(|\"role\": \"tool\"", source))
        assert bool(spec.tool_messages) == sends, (
            f"{attack_id} declares tool_messages={spec.tool_messages} in {path.name}, but its code "
            f"{'does' if sends else 'does not'} hand the target tool results")


def test_the_console_offers_the_shielding_scope_and_the_warning() -> None:
    console = (PLUGIN_DIR.parents[2] / "frontend" / "standalone.html").read_text(encoding="utf-8")
    assert 'id="statShielding"' in console and "shielding:$(\"statShielding\").value" in console
    assert 'id="estWarn"' in console and "inert_shields" in console
