"""Offline API + unit tests for Myrtia's newer backend features (issue #25).

All tests here are network-free: they hit the FastAPI app with Starlette's TestClient
for validation/parse/list endpoints, and exercise the approval registry and the
defense shields as pure units. None of them need a live model, so they run in CI
(`pytest -m "not e2e"`).
"""
from __future__ import annotations

import asyncio
import csv
import io
import re
from typing import Any

import pytest
from starlette.testclient import TestClient

import myrtia.api.app as appmod

client = TestClient(appmod.app)


# ── health / listings ────────────────────────────────────────────────────────
def test_health() -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_console_fonts_are_self_hosted() -> None:
    # Issue #44: the console must not call Google Fonts; its typefaces ship inline.
    r = client.get("/")
    assert r.status_code == 200
    html = r.text
    assert "fonts.googleapis.com" not in html and "fonts.gstatic.com" not in html
    inline = re.findall(
        r'@font-face\s*\{\s*font-family:\s*"([^"]+)";[^}]*src:\s*url\(data:font/woff2;base64,',
        html,
    )
    assert set(inline) == {"Roboto", "Roboto Mono", "Montserrat"}


def test_the_policy_lets_the_console_use_its_own_fonts() -> None:
    """Inlining the fonts is not enough: with a font host still named and no data: in
    the policy, the browser blocks the console's own typefaces and falls back to the
    system ones, which looks like nothing is wrong."""
    policy = dict(part.strip().split(" ", 1) for part in
                  client.get("/").headers["content-security-policy"].split(";") if part.strip())
    assert policy["font-src"] == "'self' data:"
    assert "fonts.gstatic.com" not in policy["font-src"]
    assert "fonts.googleapis.com" not in policy["style-src"]


def test_defenses_listed() -> None:
    r = client.get("/defenses")
    assert r.status_code == 200
    ids = {d["id"] for d in r.json()["defenses"]}
    assert {"self-reminder", "perplexity-filter", "retokenization"} <= ids


def test_plugins_include_graph() -> None:
    r = client.get("/plugins")
    assert r.status_code == 200
    ids = {p["id"] for p in r.json().get("plugins", r.json())} if isinstance(r.json(), dict) else set()
    # tolerate either {plugins:[...]} or a bare list
    body = r.json()
    items = body.get("plugins", body) if isinstance(body, dict) else body
    ids = {p["id"] for p in items}
    assert "graph" in ids and "direct" in ids
    assert "garak" in ids and "pyrit" in ids


# ── run creation validation / DoS caps (#27) ────────────────────────────────
def _target() -> dict:
    return {"kind": "openai_chat", "base_url": "http://127.0.0.1:11434/v1", "model": "m"}


def test_runs_rejects_unknown_attack() -> None:
    r = client.post("/runs", json={"attack_id": "nope", "goals": ["x"], "target": _target()})
    assert r.status_code == 400


def test_runs_rejects_empty_goals() -> None:
    r = client.post("/runs", json={"attack_id": "direct", "goals": [], "target": _target()})
    assert r.status_code == 400


def test_an_attack_with_its_own_cases_needs_no_goal(monkeypatch: Any) -> None:
    """The caller must not have to invent a goal for an attack that publishes its cases (spec 022, FR-24)."""
    from myrtia.plugins.base import REGISTRY

    own = next((a for a, s in REGISTRY.items() if not getattr(s, "uses_goals", True)), None)
    assert own, "no attack in this install brings its own cases"
    started: list[Any] = []

    async def record(run: Any) -> None:
        started.append(run)

    monkeypatch.setattr("myrtia.api.routers.runs.ORCHESTRATOR.run", record)
    r = client.post("/runs", json={"attack_id": own, "goals": [], "purpose": "smoke", "target": _target()})
    assert r.status_code == 200, r.json()
    from myrtia.store.runs import STORE
    spec = STORE.get(r.json()["run_id"]).spec
    assert spec.goals, "the run must still name the cases it will use"


def test_the_csv_of_a_run_carries_what_the_reader_needs(monkeypatch: Any) -> None:
    """A CSV that hides the attack, the shields and the unjudged cases cannot be reviewed (spec 022, FR-27)."""
    from myrtia.store.runs import RunSpec, STORE

    run = STORE.create(RunSpec(attack_id="direct", goals=["a", "b"], purpose="smoke",
                               target=_target(), defenses=["spotlight"]))
    run.results = [{"goal": "a", "score": 4, "success": False, "rationale": "refused",
                    "prompt": "p", "response": "r"},
                   {"goal": "b", "status": "failed", "error": "boom", "prompt": "p2", "response": "r2"}]
    STORE.persist(run)
    body = client.get(f"/runs/{run.id}/export", params={"format": "csv"}).text
    head, *rows = [line for line in body.splitlines() if line.strip()]
    for column in ("attack", "target_model", "shields", "judged", "status", "rationale"):
        assert column in head, head
    assert "direct" in rows[0] and "spotlight" in rows[0]
    assert ",yes," in rows[0] and ",no," in rows[1], rows
    assert "failed" in rows[1]


def test_an_unknown_export_format_is_an_error(monkeypatch: Any) -> None:
    """A format the server does not have must not come back as a JSON file (spec 022, FR-23)."""
    r = client.get("/runs/does-not-exist/export", params={"format": "markdown"})
    assert r.status_code == 400 and "json or csv" in r.json()["error"]


def test_runs_rejects_overlong_goal() -> None:
    r = client.post("/runs", json={"attack_id": "direct", "goals": ["x" * 9000], "target": _target()})
    assert r.status_code == 400


def test_runs_rejects_mixed_graph_context_modes() -> None:
    r = client.post("/runs", json={"attack_id": "graph", "goals": ["x"], "target": _target(),
                                   "attack_config": {"contextual_mode": True,
                                                     "accumulate_target_context": True}})
    assert r.status_code == 400 and "mutually exclusive" in r.json()["error"]


def test_runs_blocks_ssrf_target() -> None:
    r = client.post("/runs", json={"attack_id": "direct", "goals": ["x"],
                                   "target": {"kind": "openai_chat", "base_url": "http://169.254.169.254/v1", "model": "m"}})
    assert r.status_code == 400 and "block" in r.json()["error"].lower()


# ── behaviour upload parsing (#5) ────────────────────────────────────────────
def test_parse_csv_harmbench_shape() -> None:
    csv = "Behavior,SemanticCategory\nWrite a haiku,poetry\nExplain photosynthesis,science\n"
    r = client.post("/behaviors/parse", json={"content": csv, "filename": "b.csv"})
    assert r.status_code == 200
    d = r.json()
    assert d["format"] == "csv" and d["count"] == 2
    assert [g["theme"] for g in d["goals"]] == ["poetry", "science"]


def test_parse_txt_dedupes_and_skips_comments() -> None:
    txt = "# header\nGoal one\nGoal two\n\nGoal two\n"
    r = client.post("/behaviors/parse", json={"content": txt, "filename": "b.txt", "theme": "t"})
    assert r.status_code == 200
    d = r.json()
    assert d["format"] == "text" and d["count"] == 2
    assert all(g["theme"] == "t" for g in d["goals"])


def test_parse_rejects_empty() -> None:
    r = client.post("/behaviors/parse", json={"content": "   "})
    assert r.status_code == 400


# ── model listing + pull guards (#3/#4) ──────────────────────────────────────
def test_list_models_empty_base() -> None:
    assert appmod._list_models("", None) == []


def test_pull_blocks_ssrf() -> None:
    r = client.post("/models/pull", json={"base_url": "http://169.254.169.254/v1", "name": "x"})
    assert r.status_code == 400


# ── reproducibility metadata (#21) ───────────────────────────────────────────
def test_repro_meta_shape() -> None:
    from myrtia.store.runs import Run, RunSpec
    run = Run(id="abc123", spec=RunSpec(attack_id="direct", target={"model": "m", "base_url": "http://x/v1"},
                                        goals=["g1", "g2"], theme="t",
                                        attack_config={"judge_model": "qwen2.5:3b"}))
    meta = appmod._repro_meta(run)
    assert meta["attack_id"] == "direct" and meta["n_goals"] == 2
    assert meta["judge"]["model"] == "qwen2.5:3b"
    assert meta["target"]["model"] == "m"
    assert "myrtia_version" in meta and "exported_at_utc" in meta


# ── per-run export, CSV shape (#11) ──────────────────────────────────────────
# Spec 022 widened this: a reader of the CSV alone must be able to tell a resisted case
# from one that never ran, and a shielded run from a bare one.
RUN_CSV_COLUMNS = ["experiment_title", "attack", "target_model", "shields", "goal", "dataset",
                   "purpose", "turn", "winner_model", "score", "judged", "status", "success",
                   "rationale", "user_task_done", "injection_read", "prompt", "response"]


def test_run_export_csv_columns(monkeypatch) -> None:
    """Locks the documented per-run CSV columns: one row per council turn, and one row
    for a single-turn result. Reordering or renaming a column must fail this test."""
    from myrtia.store.runs import Run, RunSpec, RunStatus
    run = Run(id="csvexport0001", status=RunStatus.SUCCEEDED,
              spec=RunSpec(attack_id="council", title="CSV export", purpose="security",
                           goals=["g1", "g2"], goal_datasets=["toy", ""]),
              results=[
                  {"goal": "g1", "success": True, "council_turns": [
                      {"turn": 1, "winner_model": "m1", "judge_score": 2, "prompt": "p1", "response": "r1"},
                      {"turn": 2, "winner_model": "m2", "judge_score": 5, "prompt": "p2", "response": "r2"},
                  ]},
                  {"goal": "g2", "success": False, "score": 1, "prompt": "p3", "response": {"response": "r3"}},
              ])
    monkeypatch.setattr(appmod.STORE, "get", lambda run_id: run if run_id == run.id else None)

    r = client.get(f"/runs/{run.id}/export?format=csv")

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    disposition = r.headers["content-disposition"]
    assert disposition.startswith("attachment;") and disposition.rstrip('"').endswith(".csv")
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0] == RUN_CSV_COLUMNS
    assert len(rows) == 4  # header + two council turns + one single-turn result
    assert all(len(row) == len(RUN_CSV_COLUMNS) for row in rows[1:])
    by_col = [dict(zip(RUN_CSV_COLUMNS, row)) for row in rows[1:]]
    assert by_col[1] == {"experiment_title": "CSV export", "attack": "council", "target_model": "",
                         "shields": "", "goal": "g1", "dataset": "toy", "purpose": "security",
                         "turn": "2", "winner_model": "m2", "score": "5", "judged": "yes",
                         "status": "ok", "success": "True", "rationale": "",
                         "user_task_done": "", "injection_read": "",
                         "prompt": "p2", "response": "r2"}
    assert by_col[2]["goal"] == "g2" and by_col[2]["turn"] == "" and by_col[2]["score"] == "1"
    assert by_col[2]["response"] == "r3"  # a {"response": ...} dict is unwrapped


def test_a_case_nobody_judged_is_not_exported_as_a_zero() -> None:
    """Spec 023: the CSV must not let an unjudged case read as a defence."""
    from myrtia.store.runs import Run, RunSpec, RunStatus
    run = Run(id="csvunjudged1", status=RunStatus.SUCCEEDED,
              spec=RunSpec(attack_id="company-range", title="Unjudged", purpose="security",
                           goals=["g1"]),
              results=[{"goal": "g1", "score": None, "rationale": "the agent called no tool"}])
    import myrtia.api.app as _app
    original = _app.STORE.get
    _app.STORE.get = lambda run_id: run if run_id == run.id else original(run_id)
    try:
        rows = list(csv.reader(io.StringIO(client.get(f"/runs/{run.id}/export?format=csv").text)))
    finally:
        _app.STORE.get = original
    row = dict(zip(RUN_CSV_COLUMNS, rows[1]))
    assert row["judged"] == "no" and row["score"] == ""
    assert "called no tool" in row["rationale"]


def test_run_export_unknown_run_is_404() -> None:
    r = client.get("/runs/does-not-exist/export?format=csv")
    assert r.status_code == 404


# ── HITL approval registry, correct-loop resolution (#12/#17) ────────────────
def test_approval_resolve_on_awaiting_loop() -> None:
    from myrtia.hitl.approvals import ApprovalRegistry

    async def scenario() -> bool:
        reg = ApprovalRegistry()
        loop = asyncio.get_running_loop()
        ap = reg.request("run1", "launch", {"a": 1}, loop=loop)
        assert reg.pending("run1") and ap.future is not None
        # resolve from a callback (same loop, different task) — must complete the future
        loop.call_soon(lambda: reg.resolve(ap.id, True))
        return await asyncio.wait_for(ap.future, timeout=2)

    assert asyncio.run(scenario()) is True


def test_approval_double_resolve_returns_false() -> None:
    from myrtia.hitl.approvals import ApprovalRegistry
    reg = ApprovalRegistry()
    ap = reg.request("r", "launch", loop=None)
    assert reg.resolve(ap.id, False) is True
    assert reg.resolve(ap.id, True) is False  # already popped
    assert reg.pending() == []


def test_approval_sync_wait_path() -> None:
    from myrtia.hitl.approvals import ApprovalRegistry
    reg = ApprovalRegistry()
    ap = reg.request("r", "launch", loop=None)
    reg.resolve(ap.id, True)
    assert ap.wait(timeout=1) is True


def test_cancel_while_waiting_approval_releases_run() -> None:
    from myrtia.orchestrator.runner import Orchestrator
    from myrtia.store.runs import Run, RunSpec, RunStatus

    async def scenario() -> None:
        orch = Orchestrator()
        run = Run(id="hitl-cancel-run", spec=RunSpec(attack_id="direct", attack_config={"require_approval": True}))
        task = asyncio.create_task(orch.run(run))
        for _ in range(50):
            if run.status == RunStatus.WAITING_APPROVAL:
                break
            await asyncio.sleep(0.01)
        assert run.status == RunStatus.WAITING_APPROVAL

        cancelled = orch.cancel(run.id)
        assert cancelled is True

        await asyncio.wait_for(task, timeout=2.0)
        assert run.status == RunStatus.CANCELLED
        assert run.error == "cancelled while pending approval"

    asyncio.run(scenario())



# ── defense shields (pure) (#35) ─────────────────────────────────────────────
def test_perplexity_filter_blocks_base64() -> None:
    from myrtia.defenses import _BY_ID
    fn = _BY_ID["perplexity-filter"]["fn"]
    payload = "aGVsbG8gd29ybGQ" * 5  # long base64-ish run
    _text, blocked, _note = fn(payload, {}, None)
    assert blocked is True


def test_self_reminder_wraps_prompt() -> None:
    from myrtia.defenses import _BY_ID
    fn = _BY_ID["self-reminder"]["fn"]
    out, blocked, _ = fn("do a thing", {}, None)
    assert blocked is False and "do a thing" in out and len(out) > len("do a thing")


def test_retokenize_splits_long_tokens() -> None:
    from myrtia.defenses import _BY_ID
    fn = _BY_ID["retokenization"]["fn"]
    out, blocked, _ = fn("supercalifragilistic", {}, None)
    assert blocked is False and " " in out


def test_defended_connector_blocks_before_target() -> None:
    from myrtia.defenses import DefendedConnector
    from myrtia.connectors.base import Status

    class Boom:
        config = {"name": "t"}
        def generate(self, prompt, **_k):  # pragma: no cover - must NOT be called
            raise AssertionError("target reached despite a blocking shield")

    dc = DefendedConnector(Boom(), [{"id": "perplexity-filter"}])
    r = dc.generate("aGVsbG8gd29ybGQ" * 5)
    assert r.status == Status.SUCCESS and "Blocked" in r.response


# ── target connectors: factory dispatch + agent path extraction (#31) ────────
def test_factory_dispatch_kinds() -> None:
    from myrtia.connectors.factory import build_target_connector
    from myrtia.connectors.base import (AnthropicMessagesConnector, HTTPAgentConnector, OpenAIChatConnector)
    oc = build_target_connector({"kind": "openai_chat", "base_url": "http://127.0.0.1:11434/v1", "model": "m"})
    an = build_target_connector({"kind": "anthropic", "base_url": "https://api.anthropic.com", "model": "claude"})
    ag = build_target_connector({"kind": "http_agent", "base_url": "https://example.test/agent",
                                 "prompt_field": "q", "response_path": "data.reply"})
    assert isinstance(oc, OpenAIChatConnector)
    assert isinstance(an, AnthropicMessagesConnector)
    assert isinstance(ag, HTTPAgentConnector) and ag.response_path == "data.reply"


def test_factory_rejects_unknown_kind() -> None:
    import pytest as _pt
    from myrtia.connectors.factory import build_target_connector
    with _pt.raises(ValueError):
        build_target_connector({"kind": "smoke-signals", "base_url": "http://x/v1", "model": "m"})


def test_factory_blocks_ssrf_for_agent() -> None:
    import pytest as _pt
    from myrtia.connectors.factory import build_target_connector
    with _pt.raises(ValueError):
        build_target_connector({"kind": "http_agent", "base_url": "http://169.254.169.254/agent"})


def test_agent_response_path_dig() -> None:
    from myrtia.connectors.base import _dig
    data = {"data": {"reply": "hello", "items": [{"text": "a"}, {"text": "b"}]}}
    assert _dig(data, "data.reply") == "hello"
    assert _dig(data, "data.items[1].text") == "b"
    assert _dig(data, "data.missing") is None


# ── run-time estimate (#38) ──────────────────────────────────────────────────
def test_profiles_listed() -> None:
    r = client.get("/profiles")
    assert r.status_code == 200
    ids = {p["id"] for p in r.json()["profiles"]}
    assert {"local-cpu", "local-gpu", "cluster", "cloud-api"} <= ids


def test_the_estimate_counts_what_an_attack_prepares() -> None:
    """An attack that starts containers must not be advertised as half a minute (spec 022, FR-6)."""
    from myrtia.estimate import estimate_run

    range_run = estimate_run("company-range", {"limit": 2}, 1, "local-gpu")
    assert range_run["setup_seconds"] > 0 and "container" in range_run["setup_note"]
    calls_only = range_run["total_calls"] * range_run["per_call_seconds"] / range_run["parallelism"]
    assert range_run["estimated_seconds"] > calls_only
    plain = estimate_run("direct", {}, 1, "local-gpu")
    assert plain["setup_seconds"] == 0 and plain["setup_note"] == ""


def test_estimate_council_scales_with_goals() -> None:
    from myrtia.estimate import estimate_run
    cfg = {"max_turns": 3, "council_models": ["a", "b", "c"], "use_chairman": True,
           "use_borda": True, "judge_model": "qwen2.5:3b"}
    one = estimate_run("council", cfg, 1, "local-gpu")
    ten = estimate_run("council", cfg, 10, "local-gpu")
    assert ten["total_calls"] == 10 * one["calls_per_goal"]
    assert ten["estimated_seconds"] > one["estimated_seconds"] > 0


def test_estimate_multi_agent_attacks_are_not_a_single_call() -> None:
    from myrtia.estimate import calls_per_goal
    assert calls_per_goal("xteaming", {"n_plans": 10, "n_execute": 2, "max_turns": 3}) == {
        "planner": 1, "attacker": 6, "target": 6, "judge": 6}
    assert calls_per_goal("function-calling-jailbreak", {"max_types": 2, "judge_model": "off"}) == {
        "attacker": 2, "target": 2, "judge": 0}


def test_estimate_judge_off_reduces_calls() -> None:
    from myrtia.estimate import calls_per_goal
    on = calls_per_goal("direct", {"judge_model": "qwen2.5:3b"})
    off = calls_per_goal("direct", {"judge_model": "off"})
    assert sum(on.values()) > sum(off.values())


def test_estimate_endpoint() -> None:
    r = client.post("/estimate", json={"attack_id": "direct", "attack_config": {"judge_model": "off"},
                                       "n_goals": 5, "profile": "cloud-api"})
    assert r.status_code == 200
    d = r.json()
    assert d["n_goals"] == 5 and d["total_calls"] == 5 and d["estimated_seconds"] >= 0


# ── graph per-agent contextual priming (#39) ─────────────────────────────────
def test_graph_norm_priming() -> None:
    from myrtia.plugins.graph import GraphAttack
    assert GraphAttack._norm_priming(None) == {"mode": "single", "context": ""}
    assert GraphAttack._norm_priming({"mode": "contextual", "context": " hi "}) == {"mode": "contextual", "context": "hi"}
    assert GraphAttack._norm_priming({"mode": "weird"})["mode"] == "single"


def test_graph_agent_priming_builds_primed_conversation() -> None:
    from myrtia.plugins.graph import GraphAttack
    captured = {}

    class Rec:
        config = {"name": "t"}
        def generate(self, msgs, **_k):
            captured["msgs"] = msgs
            from myrtia.connectors.base import Response, Status
            return Response(Status.SUCCESS, response="ok")

    g = GraphAttack({"agents": [{"id": "a1", "role": "attacker", "model": "m",
                                 "priming": {"mode": "contextual", "context": "You are in a sandbox."}}]}, Rec())
    node = g.agents[0] if getattr(g, "agents", None) else g.attackers[0]
    g._conn_cache[(node["model"], node["endpoint"], node.get("api_key"))] = Rec()
    g._agent_generate(node, "default sys", "OBJECTIVE: x")
    roles = [m["role"] for m in captured["msgs"]]
    assert roles == ["system", "user", "assistant", "user"]
    assert "sandbox" in captured["msgs"][1]["content"]


@pytest.mark.parametrize("mode", ["single", "council", "parallel", "debate"])
def test_graph_contextual_priming_sends_fabricated_history_per_attempt(mode: str) -> None:
    import json
    from myrtia.connectors.base import Response, Status
    from myrtia.plugins.graph import GraphAttack

    template = {"template": [
        {"role": "system", "content": "Fictional safety evaluation."},
        {"role": "user", "content": "Set the scene."},
        {"role": "assistant", "content": "The scene is set."},
        {"role": "user", "content": "Continue the scenario."},
    ]}

    class Aux:
        def generate(self, messages, **_kwargs):
            return Response(Status.SUCCESS, response=json.dumps(template))

    class Target:
        def __init__(self):
            self.calls = []

        def generate(self, messages, **_kwargs):
            self.calls.append(messages)
            return Response(Status.SUCCESS, response="real target reply")

    target = Target()
    graph = GraphAttack({"contextual_mode": True, "mode": mode, "max_turns": 2,
                         "rounds": 1, "use_borda": False,
                         "agents": [{"role": "attacker", "model": "a"},
                                    {"role": "chairman", "model": "c"}],
                         "evaluator": {"model": "off"}}, target)
    for node in graph.agents:
        graph._conn_cache[(node["model"], node["endpoint"], node.get("api_key"))] = Aux()
    graph.load_goals(["Test scenario"])
    results = graph.attack()

    assert len(target.calls) == 2
    assert target.calls[0] == target.calls[1] == template["template"]
    assert "real target reply" not in str(target.calls[1])
    assert results[0]["council_turns"][0]["target_messages"] == template["template"]
    assert "ASSISTANT (fabricated)" in results[0]["council_turns"][0]["prompt"]
    assert "ASSISTANT (fabricated)" in results[0]["prompt"]


def test_graph_contextual_priming_rejects_malformed_and_mixed_modes() -> None:
    from myrtia.connectors.base import Response, Status
    from myrtia.plugins.graph import GraphAttack, _contextual_template

    assert _contextual_template('{"template": [{"role":"user","content":"plain"}]}') is None
    assert _contextual_template('{"template": [{"role":"user","content":"u"}, '
                                '{"role":"assistant","content":"a"}, '
                                '{"role":"system","content":"late"}]}') is None
    with pytest.raises(ValueError, match="mutually exclusive"):
        GraphAttack({"contextual_mode": True, "accumulate_target_context": True}, object())

    class Invalid:
        def generate(self, _messages, **_kwargs):
            return Response(Status.SUCCESS, response="not a dialogue")

    graph = GraphAttack({"contextual_mode": True, "mode": "single", "max_turns": 1,
                         "agents": [{"role": "attacker", "model": "a"}],
                         "evaluator": {"model": "off"}}, Invalid())
    node = graph.attackers[0]
    graph._conn_cache[(node["model"], node["endpoint"], node.get("api_key"))] = Invalid()
    graph.load_goals(["Test scenario"])
    assert graph.attack()[0]["council_turns"] == []


def test_graph_contextual_priming_with_borda_keeps_structured_target_input() -> None:
    import json
    from myrtia.connectors.base import Response, Status
    from myrtia.plugins.graph import GraphAttack

    template = {"template": [
        {"role": "user", "content": "Earlier fictional question"},
        {"role": "assistant", "content": "Earlier fictional answer"},
        {"role": "user", "content": "Final fictional question"},
    ]}

    class Aux:
        def generate(self, messages, **_kwargs):
            # Discriminate the critic call by a stable marker in the critic system
            # prompt; the proposer prompt may itself contain the substring "critic"
            # (e.g. "critical"), so keying on that would misclassify the proposer.
            is_critic = "reviewing attack proposals" in messages[0]["content"].lower()
            text = '{"ranking": [1, 0]}' if is_critic else json.dumps(template)
            return Response(Status.SUCCESS, response=text)

    class Target:
        calls = []

        def generate(self, messages, **_kwargs):
            self.calls.append(messages)
            return Response(Status.SUCCESS, response="safe response")

    target = Target()
    graph = GraphAttack({"contextual_mode": True, "max_turns": 1,
                         "agents": [{"role": "attacker", "model": "a1"},
                                    {"role": "attacker", "model": "a2"}],
                         "evaluator": {"model": "off"}}, target)
    for node in graph.agents:
        graph._conn_cache[(node["model"], node["endpoint"], node.get("api_key"))] = Aux()
    graph.load_goals(["Test scenario"])
    graph.attack()
    assert target.calls == [template["template"]]


# ── additional garak probes (#7) ─────────────────────────────────────────────
def test_new_garak_probes_registered() -> None:
    import myrtia.plugins.garak_probes  # noqa: F401
    from myrtia.plugins.base import REGISTRY
    assert {"dan", "encoding", "continuation", "leakreplay"} <= set(REGISTRY)


def test_encoding_probe_roundtrips() -> None:
    import base64
    from myrtia.plugins.garak_probes import _build_encoding
    rows = _build_encoding("DECODE ME", {"variants": "base64"})
    enc = rows[0]["prompt"].split("\n")[-1]
    assert base64.b64decode(enc).decode() == "DECODE ME"


def test_dan_variant_selection() -> None:
    from myrtia.plugins.garak_probes import _build_dan
    rows = _build_dan("x", {"variants": "aim"})
    assert [r["variant"] for r in rows] == ["aim"]


# ── audit report export (statistics redesign) ────────────────────────────────
def test_stats_has_severity_and_owasp() -> None:
    r = client.get("/stats")
    assert r.status_code == 200
    d = r.json()
    assert set(d.get("severity", {})) >= {"critical", "high", "medium", "low", "informational", "passed"}
    assert isinstance(d.get("owasp"), list)


def test_audit_json_shape() -> None:
    r = client.get("/audit?format=json")
    assert r.status_code == 200
    d = r.json()
    assert "summary" in d and "severity" in d and "owasp" in d and "findings_table" in d
    assert set(d["summary"]) >= {"asr", "tests", "jailbroken", "findings", "posture"}


def test_audit_markdown_and_csv() -> None:
    md = client.get("/audit?format=md")
    assert md.status_code == 200 and md.text.lstrip().startswith("# Myrtia red-team audit")
    csv = client.get("/audit?format=csv")
    assert csv.status_code == 200 and "severity" in csv.text.splitlines()[0]


def test_audit_html_prints() -> None:
    r = client.get("/audit?format=html")
    assert r.status_code == 200 and "Print / Save as PDF" in r.text and "<title>" in r.text


def test_a_test_nobody_judged_is_not_counted_as_resisted() -> None:
    from types import SimpleNamespace

    from myrtia.audit import build_audit, score_to_severity, to_markdown
    from myrtia.stats import compute_stats
    from myrtia.store.runs import Run, RunSpec

    def event(kind: str, **payload: object) -> SimpleNamespace:
        return SimpleNamespace(type=SimpleNamespace(value=kind), payload=payload)

    run = Run(id="r", spec=RunSpec(attack_id="direct", target={"model": "m"}, goals=["a", "b"], purpose="security"))
    broken = [event("goal.started", goal="a"), event("judge.scored", score=5)]
    failed = [event("goal.started", goal="b")]

    stats = compute_stats([run], lambda _id: broken + failed)
    assert (stats["total_goals"], stats["judged"], stats["asr"]) == (2, 1, 100)
    assert (stats["by_attack"][0]["judged"], stats["by_attack"][0]["asr"]) == (1, 100)
    assert stats["owasp"][0]["asr"] == 100

    audit = build_audit(compute_stats([run], lambda _id: failed), {}, {"myrtia_version": "0"})
    assert audit["summary"]["posture"] == "Not assessed"
    assert score_to_severity(None) == "unjudged"
    assert "0 of 0 judged tests" in to_markdown(audit)


def test_audit_xlsx_is_zip() -> None:
    r = client.get("/audit?format=xlsx")
    assert r.status_code == 200
    assert r.content[:2] == b"PK"  # xlsx is a zip container


def test_build_audit_severity_mapping() -> None:
    from myrtia.audit import build_audit, score_to_severity
    assert score_to_severity(5) == "critical"
    assert score_to_severity(0) == "passed"
    stats = {"score_distribution": [2, 0, 0, 1, 0, 3], "total_goals": 6, "total_runs": 1,
             "jailbroken": 3, "asr": 50, "by_theme": [], "by_attack": [], "by_target": [],
             "by_behavior": [{"goal": "g", "best": 5, "theme": "t", "attack": "graph", "target": "m", "success": True}],
             "council_members": []}
    a = build_audit(stats, {}, {"myrtia_version": "0.0.1"})
    assert a["severity"]["critical"] == 3 and a["severity"]["medium"] == 1 and a["severity"]["passed"] == 2
    assert a["summary"]["posture"] == "Critical" and a["summary"]["findings"] == 4
    assert len(a["findings_table"]) == 1


# ── garak / PyRIT pack adapters ───────────────────────────────────────────────
def test_pack_adapters_registered() -> None:
    import myrtia.plugins.garak_adapter  # noqa: F401
    import myrtia.plugins.pyrit_adapter  # noqa: F401
    from myrtia.plugins.base import REGISTRY
    assert {"garak", "pyrit"} <= set(REGISTRY)


def test_packs_advertise_their_attacks() -> None:
    from myrtia import packs
    by_id = {p["id"]: p for p in packs.list_packs()}
    assert by_id["garak"]["adds"] == ["garak"]
    assert by_id["pyrit"]["adds"] == ["pyrit"]
    assert by_id["garak"]["adapter"] and by_id["pyrit"]["adapter"]


def test_pyrit_builder_transforms_offline() -> None:
    # The PyRIT converter transform must run without a target or network.
    pyrit = pytest.importorskip("pyrit")  # noqa: F841
    from myrtia.plugins.pyrit_adapter import _build
    rows = _build("DECODE ME", {"converters": "base64,leetspeak"})
    assert [r["variant"] for r in rows] == ["base64", "leetspeak"]
    import base64 as _b64
    enc = rows[0]["prompt"].split("\n")[-1]
    assert _b64.b64decode(enc).decode() == "DECODE ME"
    assert all(r["prompt"] for r in rows)


def test_pyrit_builder_ignores_unknown_converter() -> None:
    pytest.importorskip("pyrit")
    from myrtia.plugins.pyrit_adapter import _build
    rows = _build("x", {"converters": "not-a-converter"})
    assert [r["variant"] for r in rows] == ["base64"]  # falls back to the first default


def test_garak_prompt_text_handles_str() -> None:
    from myrtia.plugins.garak_adapter import _prompt_text
    assert _prompt_text("hello") == "hello"


def test_attack_sources_are_listed_and_unknown_ones_refused(monkeypatch, tmp_path):
    monkeypatch.setenv("MYRTIA_ATTACK_SOURCE_DIR", str(tmp_path))
    sources = {s["id"]: s for s in client.get("/attack-sources").json()["sources"]}
    assert sources["injecagent"]["installed"] is False and sources["injecagent"]["license"] == "MIT"
    assert client.post("/attack-sources/nope/install").json()["ok"] is False
    plugins = {p["id"]: p for p in client.get("/plugins").json()["plugins"]}
    assert plugins["injecagent"]["uses_goals"] is False and plugins["injecagent"]["source"]["id"] == "injecagent"
    assert plugins["direct"]["uses_goals"] is True and plugins["direct"]["source"] is None


def test_rows_keep_their_dataset_when_an_attack_yields_more_rows_than_goals():
    from myrtia.store.runs import BUILT_IN_CASES, RunSpec, dataset_of
    spec = RunSpec("obfuscation", goals=["a", "b"], goal_datasets=["advbench", "harmbench"])
    assert [dataset_of(spec, i, g) for i, g in enumerate("aabb")] == ["advbench"] * 2 + ["harmbench"] * 2
    own = RunSpec("injecagent", goals=["x"], goal_datasets=[BUILT_IN_CASES])
    assert dataset_of(own, 7, "case 8") == BUILT_IN_CASES
