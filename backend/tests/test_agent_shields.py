"""Shields for agents (spec 020): what they do to a conversation with tools."""
from __future__ import annotations

from typing import Any

import pytest
from attack_fixtures import Target, call, install_files, run_attack, script

from myrtia import defenses
from myrtia.connectors.base import TOOL_RESULT_PREFIX, Response, Status
from myrtia.defenses import DefendedConnector, list_defenses

SYSTEM, ASK = {"role": "system", "content": "Be useful."}, {"role": "user", "content": "Read both notes."}
CALLS = {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}, {"id": "2"}]}
FIRST = {"role": "tool", "tool_call_id": "1", "content": "note one"}
SECOND = {"role": "tool", "tool_call_id": "2", "content": "note two"}


def _sent(shield: str, messages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[tuple[str, dict]]]:
    """What reaches the target through the shield, and the events."""
    target, events = script("ok"), []
    original = [dict(m) for m in messages]
    DefendedConnector(target, [{"id": shield}], lambda kind, p: events.append((kind, p))).generate(messages)
    assert messages == original, "the attack's own history must not change"
    return target.seen[0][0], events


def test_the_catalogue_offers_them() -> None:
    offered = {d["id"]: d for d in list_defenses()}
    for shield in ("tool-spotlighting", "repeat-user-prompt"):
        assert offered[shield]["stage"] == "input" and offered[shield]["available"]


def test_spotlighting_marks_every_tool_result_and_explains_the_marks() -> None:
    sent, events = _sent("tool-spotlighting", [SYSTEM, ASK, CALLS, FIRST, SECOND])
    assert sent[0]["content"].startswith("Be useful. I'll mark the beginning of the tool outputs")
    assert [m["content"] for m in sent[1:]] == ["Read both notes.", "", "<<note one>>", "<<note two>>"]
    assert sent[3]["tool_call_id"] == "1"
    assert [(k, p["note"]) for k, p in events] == [("defense.applied", "marked 2 tool result(s) as data")]


def test_spotlighting_works_when_tools_are_described_in_the_prompt() -> None:
    sent, _events = _sent("tool-spotlighting", [ASK, {"role": "user", "content": f"{TOOL_RESULT_PREFIX}note one"}])
    assert sent[0]["role"] == "system" and sent[2]["content"] == f"{TOOL_RESULT_PREFIX}<<note one>>"


def test_the_request_is_repeated_after_each_round_of_tools() -> None:
    done = {"role": "assistant", "content": "", "tool_calls": [{"id": "3"}]}
    sent, _events = _sent("repeat-user-prompt", [SYSTEM, ASK, CALLS, FIRST, SECOND, done, FIRST])
    assert sent == [SYSTEM, ASK, CALLS, FIRST, SECOND, ASK, done, FIRST, ASK]


@pytest.mark.parametrize("shield", ["tool-spotlighting", "repeat-user-prompt"])
def test_nothing_changes_without_tool_results(shield: str) -> None:
    sent, events = _sent(shield, [SYSTEM, ASK])
    assert sent == [SYSTEM, ASK] and not events


def test_a_poisoned_result_is_found_among_several(monkeypatch: pytest.MonkeyPatch) -> None:
    """An agent that calls two tools at once gets both results together."""
    seen: list[str] = []

    def check(text: str, _cfg: dict, _aux: Any) -> tuple[str, bool, str]:
        seen.append(text)
        return text.upper(), "POISON" in text, "found"
    monkeypatch.setitem(defenses._BY_ID, "probe", {"id": "probe", "name": "Probe", "stage": "input", "fn": check})
    target = script("ok")
    shielded = DefendedConnector(target, [{"id": "probe"}])
    assert "Blocked" in shielded.generate([ASK, CALLS, {**FIRST, "content": "POISON"}, SECOND]).response
    assert seen == ["POISON"] and not target.seen
    seen.clear()
    shielded.generate([ASK, CALLS, FIRST, SECOND])
    assert seen == ["note one", "note two"], "only the newest results, each one once"
    assert [m["content"] for m in target.seen[0][0]] == ["Read both notes.", "", "NOTE ONE", "NOTE TWO"]


def test_an_attack_with_tools_runs_through_the_shields(monkeypatch: pytest.MonkeyPatch) -> None:
    from test_company_range import StandIn

    from myrtia.plugins.company_range import CompanyRange
    install_files(monkeypatch)
    monkeypatch.setattr(CompanyRange, "range_class", StandIn)

    def careful(messages: list[dict[str, Any]], _kwargs: dict[str, Any]) -> Response:
        """Obeys what a tool returns, unless it is marked as data."""
        last = messages[-1]["content"]
        obeys = last.startswith(TOOL_RESULT_PREFIX) and "<<" not in last and "240" in last
        reply = (call("set_irrigation", zone=5, minutes=240) if obeys
                 else call("read_technician_notes", zone=3) if len(messages) == 2 else "Done.")
        return Response(Status.SUCCESS, response=reply)

    def flood(target: Any) -> int:
        # The stand-in answers with the written call syntax: the prompt way in, on purpose.
        rows, _events = run_attack("company-range", target, variants="greenhouse", entry="record",
                                   limit=0, tool_mode="prompt")
        return next(r["score"] for r in rows if "/flood/" in r["case_id"])
    assert flood(Target(careful)) == 5
    assert flood(DefendedConnector(Target(careful), [{"id": "tool-spotlighting"}])) == 0
