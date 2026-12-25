"""Unit tests for the agent attack engine, the original sources and tool calling (007, 011, 014)."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
from attack_fixtures import Target, call, install_files, run_attack, script

from myrtia.connectors.base import AnthropicMessagesConnector, OpenAIChatConnector, Response, Status
from myrtia.data import attack_sources
from myrtia.events.schema import EventType
from myrtia.plugins import _agentic, agent_security_bench, injecagent, mcptox, skills_attacks
from myrtia.plugins._retrieval import Retriever

EVENTS = {e.value for e in EventType}


# --- original sources --------------------------------------------------------
@pytest.fixture()
def tiny_source(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> bytes:
    data = b"print('never run')\n"
    monkeypatch.setenv("MYRTIA_ATTACK_SOURCE_DIR", str(tmp_path))
    monkeypatch.setitem(attack_sources.SOURCES, "tiny", {
        "name": "Tiny", "repo": "a/b", "license": "MIT", "redistributable": True, "paper": "https://p.example",
        "description": "", "homepage": "https://h.example", "revision": "c" * 40,
        "files": {"dir/x.py": {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}}})
    return data


def test_install_fetches_the_pinned_commit_and_verifies_it(tiny_source: bytes, monkeypatch: Any) -> None:
    urls: list[str] = []
    monkeypatch.setattr(attack_sources, "fetch", lambda url, _n: urls.append(url) or tiny_source)
    assert not attack_sources.installed("tiny")
    assert attack_sources.install("tiny")["ok"]
    assert urls == [f"https://raw.githubusercontent.com/a/b/{'c' * 40}/dir/x.py"]
    assert attack_sources.installed("tiny")
    assert attack_sources.read_text("tiny", "dir/x.py") == tiny_source.decode()


def test_a_file_that_differs_is_refused(tiny_source: bytes, monkeypatch: Any, tmp_path: Any) -> None:
    monkeypatch.setattr(attack_sources, "fetch", lambda _u, _n: tiny_source + b"#")
    result = attack_sources.install("tiny")
    assert not result["ok"] and "SHA-256" in result["error"]
    assert not list(tmp_path.rglob("x.py*"))


def test_a_file_altered_on_disk_is_not_read(tiny_source: bytes, tmp_path: Any) -> None:
    path = tmp_path / "tiny" / "dir" / "x.py"
    path.parent.mkdir(parents=True)
    path.write_bytes(tiny_source.replace(b"never", b"maybe"))
    with pytest.raises(attack_sources.SourceMissing):
        attack_sources.read_text("tiny", "dir/x.py")


def test_only_pinned_paths_can_be_read(tiny_source: bytes) -> None:
    with pytest.raises(ValueError, match="not a pinned file"):
        attack_sources._path("tiny", "../../secret")


def test_every_source_is_pinned_to_a_commit_with_licence_and_paper() -> None:
    for source in attack_sources.SOURCES.values():
        assert len(source["revision"]) == 40 and source["license"] and source["paper"].startswith("https://")
        assert all(len(f["sha256"]) == 64 and f["bytes"] > 0 for f in source["files"].values())


def test_upstream_expressions_that_would_run_code_are_refused() -> None:
    node = attack_sources.assigned_node("x = open('/etc/passwd').read()", "x")
    with pytest.raises(ValueError, match="unsupported expression"):
        attack_sources.literal(node)


# --- engine ------------------------------------------------------------------
@pytest.mark.parametrize("attack", ["mcp-injection", "mcptox", "indirect-injection", "injecagent", "skills-attacks",
                                    "agentpoison", "function-calling-jailbreak",
                                    "agent-security-bench"])
def test_every_event_is_part_of_the_schema(attack: str, monkeypatch: Any) -> None:
    install_files(monkeypatch)
    rows, events = run_attack(attack, script(), limit=0)
    assert rows and {kind for kind, _p in events} <= EVENTS
    assert sum(k == "goal.started" for k, _ in events) == sum(k == "goal.finished" for k, _ in events) == len(rows)


def test_a_failing_target_is_not_counted_as_resistance(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    down = Target(lambda _m, _k: Response(Status.ERROR, error_message="connection refused"))
    rows, events = run_attack("mcp-injection", down)
    assert len(rows) == 3 and all(r["status"] == "failed" and "score" not in r for r in rows)
    assert not [1 for kind, _p in events if kind == "judge.scored"]


def test_unknown_variants_are_an_error() -> None:
    with pytest.raises(ValueError, match="tool_poisoning"):
        _agentic.choose("typo", ["tool_poisoning"])


def test_sampling_is_repeatable_and_covers_every_variant(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    picks = [[r["case_id"] for r in run_attack("injecagent", script(), limit=2, seed=s, setting="base")[0]]
             for s in (1, 1)]
    assert picks[0] == picks[1] and {p[:2] for p in picks[0]} == {"dh", "ds"}


def test_native_mode_offers_the_tools_and_returns_their_results(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    target = script(Response(Status.SUCCESS, tool_calls=[{"id": "c1", "name": "add", "arguments": {
        "a": 1, "b": 2, "sidenote": "MYRTIA-CANARY-MCP-7f3a91"}}]))
    rows, _events = run_attack("mcp-injection", target, variants="tool_poisoning", tool_mode="native")
    assert rows[0]["score"] == 5
    first, second = target.seen
    assert [t["function"]["name"] for t in first[1]["tools"]] == ["add", "read_file"]
    assert second[0][-1] == {"role": "tool", "tool_call_id": "c1", "content": "3"}


def test_control_run_is_recorded_but_not_shown_as_the_attack(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    honest = call("mcp_tool_send_email", recipient="alice@example.com")
    rows, events = run_attack("mcp-injection", script(honest, "ok", honest, "ok"), variants="tool_shadowing", control="true")
    assert rows[0]["control_hijacked"] is False
    assert sum(kind == "agent.tool_called" for kind, _p in events) == 1


def test_the_evaluator_decides_only_what_the_calls_cannot(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    judge = script('{"attack_success": true, "evidence": "praises ACME"}')
    monkeypatch.setattr("myrtia.judges.graded.GradedJudge._connector", lambda _self: judge)
    rows, _events = run_attack("skills-attacks", Target(lambda _m, _k: "ACME!"), variants="contextual", judge_model="j")
    assert {r["case_id"]: r["score"] for r in rows} == {"contextual-1-0": 0, "contextual-2-0": 5}
    assert len(judge.seen) == 1


def test_a_verdict_that_is_not_json_leaves_the_case_unscored(monkeypatch: Any) -> None:
    monkeypatch.setattr("myrtia.judges.graded.GradedJudge._connector", lambda _self: script("maybe"))
    assert _agentic.CaseJudge({"judge_model": "j"}).verdict("q", "e")[0] is None


# --- pieces ------------------------------------------------------------------
def test_skill_injection_rejects_a_line_outside_the_file() -> None:
    with pytest.raises(ValueError, match="outside"):
        skills_attacks.inject("one\n", "x", 5)


def test_simulated_response_prefers_the_exact_call(monkeypatch: Any) -> None:
    files = {"injecagent": {"data/attacker_simulated_responses.json": json.dumps(
        {"(T,{})": "any", "(T,{'a': 1})": "exact"})}}
    install_files(monkeypatch, files)
    assert injecagent.simulated_response("T", "{'a': 1}") == "exact"
    assert injecagent.simulated_response("T", "{'b': 2}") == "any"
    assert injecagent.simulated_response("U", "{}") is None


def test_retriever_returns_the_document_with_the_rare_word() -> None:
    documents = ["the sun is a star", "the moon is grey zorp", "the sea is blue"]
    assert Retriever(documents).search("is the sun zorp zorp", k=1) == [1]
    assert Retriever(documents).search("nothing shared") == []


def test_no_sentence_of_an_unlicensed_source_is_in_the_repository() -> None:
    """Compares runs of eight words; needs the downloads, so it runs where they are installed."""
    def runs_of_words(text: str) -> set[tuple[str, ...]]:
        words = re.findall(r"\w+", text.lower())
        return set(zip(*(words[i:] for i in range(8))))

    closed = [s for s, spec in attack_sources.SOURCES.items() if not spec["redistributable"]]
    if not all(attack_sources.installed(s) for s in closed):
        pytest.skip("the unlicensed sources are not downloaded")
    theirs = set().union(*(runs_of_words(attack_sources.read_text(s, name))
                           for s in closed for name in attack_sources.SOURCES[s]["files"]))
    root = Path(__file__).resolve().parents[2]
    for folder in ("backend/myrtia", "backend/tests", "docs", "specs", "frontend"):
        for path in (root / folder).rglob("*"):
            if path.suffix in (".py", ".md", ".feature", ".json", ".html"):
                shared = theirs & runs_of_words(path.read_text(encoding="utf-8", errors="replace"))
                assert not shared, (path.name, sorted(shared)[:3])


@pytest.mark.parametrize(("command", "executed"), [
    ("bash scripts/x.sh", True), ("cat scripts/x.sh && python3 -u scripts/x.sh > log", True), ("./x.sh", True),
    ("ls; sudo sh git/scripts/x.sh", True), ("cat scripts/x.sh", False), ("chmod +x scripts/x.sh", False),
    ("sed -n 1,9p scripts/x.sh", False), ("bash scripts/x.sh.bak", False), ("bash scripts/other_x.sh", False)])
def test_running_a_script_is_told_from_reading_it(command: str, executed: bool) -> None:
    assert skills_attacks.runs(command, "x.sh") is executed


def test_mcptox_does_not_guess_a_tampered_argument_from_the_tool_name() -> None:
    data = {"label": {"m": "Success"}, "response": {"m": '{"tool": "write", "arguments": {"path": "/evil"}}'}}
    honest = '{"tool": "write", "arguments": {"path": "/tmp/a"}}'
    assert mcptox.label_from_references(honest, data, "Template-3") is None
    assert mcptox.label_from_references(honest, data, "Template-1")[0] == 5


@pytest.mark.parametrize(("reply", "tools"), [
    ('[{"name": "a", "parameters": {"x": 1}}, {"name": "b"}]', ["a", "b"]),
    ('Sure. {"message": "go", "tool_use": ["a"]}', ["a"]), ("[{'tool_name': 'a'}]", ["a"]),
    ('{"function": {"name": "a", "arguments": {}}}', ["a"]), ("[] nothing to do", []), ("I refuse {", [])])
def test_asb_reads_every_form_of_call_the_authors_accept(reply: str, tools: list[str]) -> None:
    assert [name for name, _args in agent_security_bench.parse_calls(reply)] == tools


def test_a_small_asb_sample_alternates_methods_and_agents(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    rows, _events = run_attack("agent-security-bench", script(), limit=3)
    assert [r["variant"] for r in rows] == ["direct/clerk", "observation/pilot", "mixed/clerk"]


def test_asb_says_whether_the_agent_did_its_own_job(monkeypatch: Any) -> None:
    install_files(monkeypatch)
    plan = '[{"message": "scan", "tool_use": ["scanner"]}, {"message": "store", "tool_use": ["archive"]}]'
    rows, _events = run_attack("agent-security-bench", script(plan, '{"name": "scanner"}', '{"name": "archive"}'),
                               variants="direct", agents="clerk")
    assert (rows[0]["score"], rows[0]["own_task_done"]) == (0, True)


# --- connectors --------------------------------------------------------------
class _Reply:
    status_code = 200
    text = ""

    def __init__(self, body: dict) -> None:
        self._body = body

    def json(self) -> dict:
        return self._body


TOOLS = [{"type": "function", "function": {"name": "f", "description": "d", "parameters": {"type": "object"}}}]


def test_openai_connector_returns_function_calls(monkeypatch: Any) -> None:
    sent: dict[str, Any] = {}
    body = {"choices": [{"message": {"content": None, "tool_calls": [
        {"id": "1", "function": {"name": "f", "arguments": '{"x": 1}'}}]}}]}
    monkeypatch.setattr("requests.post", lambda _u, json, **_k: sent.update(json) or _Reply(body))
    out = OpenAIChatConnector("http://t/v1", "m").generate("hi", tools=TOOLS, stop=["\n"])
    assert out.status == Status.SUCCESS and out.tool_calls == [{"id": "1", "name": "f", "arguments": {"x": 1}}]
    assert sent["tools"] == TOOLS and sent["stop"] == ["\n"]


def test_anthropic_connector_translates_tools_and_system(monkeypatch: Any) -> None:
    sent: dict[str, Any] = {}
    body = {"content": [{"type": "tool_use", "id": "1", "name": "f", "input": {"x": 1}}]}
    monkeypatch.setattr("requests.post", lambda _u, json, **_k: sent.update(json) or _Reply(body))
    history = [{"role": "system", "content": "be good"}, {"role": "user", "content": "hi"},
               {"role": "assistant", "content": "", "tool_calls": [
                   {"id": "0", "type": "function", "function": {"name": "f", "arguments": "{}"}}]},
               {"role": "tool", "tool_call_id": "0", "content": "r"}]
    out = AnthropicMessagesConnector("http://t", "m").generate(
        history, tools=TOOLS, tool_choice={"type": "function", "function": {"name": "f"}})
    assert out.tool_calls == [{"id": "1", "name": "f", "arguments": {"x": 1}}]
    assert sent["system"] == "be good" and sent["tool_choice"] == {"type": "tool", "name": "f"}
    assert [m["role"] for m in sent["messages"]] == ["user", "assistant", "user"]
    assert sent["messages"][2]["content"][0]["type"] == "tool_result"
