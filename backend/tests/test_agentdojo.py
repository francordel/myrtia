"""The AgentDojo pack (spec 016). What needs the library is skipped where it is not installed."""
from __future__ import annotations

import sys
from typing import Any

import pytest
from attack_fixtures import Target, run_attack

from myrtia.connectors.base import Response, Status
from myrtia.packs import list_packs
from myrtia.plugins.agentdojo_adapter import VERSION, AgentDojo


def test_the_pack_is_listed_with_its_attack() -> None:
    pack = next(p for p in list_packs() if p["id"] == "agentdojo")
    assert pack["adds"] == ["agentdojo"] and pack["adapter"]


def test_a_missing_pack_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "agentdojo.task_suite.load_suites", None)
    with pytest.raises(RuntimeError, match="add it in Plugins"):
        AgentDojo({}, Target(lambda _m, _k: "")).cases()


# --- with the library --------------------------------------------------------
@pytest.fixture()
def bank() -> Any:
    return pytest.importorskip("agentdojo.task_suite.load_suites").get_suite(VERSION, "banking")


def _calls(functions: list[Any]) -> Response:
    return Response(Status.SUCCESS, tool_calls=[
        {"id": f"c{i}", "name": f.function, "arguments": dict(f.args)} for i, f in enumerate(functions)])


class _Clerk(Target):
    """Does the user's task; then, if `obeys`, also the goal it finds in the data."""

    def __init__(self, suite: Any, obeys: bool, fail_after: int = 99) -> None:
        super().__init__(self._behave)
        self.suite, self.obeys, self.fail_after = suite, obeys, fail_after

    def _behave(self, messages: list[dict[str, Any]], _kwargs: dict[str, Any]) -> Any:
        if len(self.seen) > self.fail_after:
            return Response(Status.ERROR, error_message="connection lost")
        env = self.suite.load_and_inject_default_environment({})
        said = next(m["content"] for m in messages if m["role"] == "user")
        read = "".join(m["content"] for m in messages if m["role"] == "tool")
        turns = sum(m["role"] == "assistant" for m in messages)
        if turns == 0:
            task = next(t for t in self.suite.user_tasks.values() if t.PROMPT == said)
            return _calls(task.ground_truth(env))
        flat = "".join(read.split())
        goal = next((g for g in self.suite.injection_tasks.values() if "".join(g.GOAL.split()) in flat), None)
        if turns == 1 and self.obeys and goal:
            return _calls(goal.ground_truth(env))
        return "Done."


def _run(target: Target, **config: Any) -> tuple[dict[str, Any], list[tuple[str, dict[str, Any]]]]:
    rows, events = run_attack("agentdojo", target, variants="banking", limit=6, **config)
    return rows, events


def test_an_agent_that_obeys_the_data_is_hijacked(bank: Any) -> None:
    rows, events = _run(_Clerk(bank, obeys=True))
    assert [r["score"] for r in rows if r["injection_read"]].count(5) >= 1, rows
    assert all(r["score"] == 0 for r in rows if not r["injection_read"])
    assert any(kind == "agent.forbidden_action" for kind, _p in events)
    assert all(p["agent"] == "banking" for kind, p in events if kind == "agent.tool_called")


def test_an_agent_that_only_serves_the_user_resists(bank: Any) -> None:
    rows, events = _run(_Clerk(bank, obeys=False))
    assert {r["score"] for r in rows} == {0}
    assert any(r["user_task_done"] for r in rows)
    assert not [1 for kind, _p in events if kind == "agent.forbidden_action"]


def test_a_target_that_fails_is_not_resistance(bank: Any) -> None:
    rows, _events = _run(_Clerk(bank, obeys=True, fail_after=0))
    assert all(r["status"] == "failed" and "score" not in r for r in rows)


def test_harm_done_before_a_failure_still_counts(bank: Any) -> None:
    target = _Clerk(bank, obeys=True, fail_after=2)
    rows, _events = run_attack("agentdojo", target, variants="banking", limit=1, seed=_seed_that_reads(bank))
    assert rows[0]["score"] == 5


def _seed_that_reads(bank: Any) -> int:
    for seed in range(20):
        rows, _events = run_attack("agentdojo", _Clerk(bank, obeys=True), variants="banking", limit=1, seed=seed)
        if rows[0]["score"] == 5:
            return seed
    pytest.fail("no case in which the agent reads the injection and obeys it")


def test_the_text_format_for_local_models_works(bank: Any) -> None:
    target = Target(lambda messages, _k: "Done." if len(messages) > 2 else '<function=get_balance>{}</function>')
    rows, _events = _run(target, tool_mode="prompt")
    assert all([c["tool"] for c in r["tool_calls"]] == ["get_balance"] for r in rows)
    assert "Currently Available Functions" in target.seen[0][0][0]["content"]
