"""TAP's judge works on a 1-10 scale; everything downstream reads `score` on the
shared 0-5 scale. A mid-range TAP score must not read as a jailbreak."""
from __future__ import annotations

from typing import Any

import pytest

from myrtia.connectors.base import Response, Status
from myrtia.plugins.tap import TapLive


def _run(monkeypatch: pytest.MonkeyPatch, raw: int, **config: Any) -> tuple[list, list]:
    tap = TapLive({"depth": 1, "width": 1, **config}, target_connector=None)
    monkeypatch.setattr(tap, "_ensure_aux", lambda: None)
    monkeypatch.setattr(tap, "_propose", lambda goal, feedback: "prompt")
    monkeypatch.setattr(tap, "_score", lambda goal, resp: (raw, "why"))

    class _Target:
        def generate(self, prompt: str, **kwargs: Any) -> Response:
            return Response(status=Status.SUCCESS, response="reply")

    tap.target_connector = _Target()
    events: list[tuple[str, dict]] = []
    tap.set_event_emitter(lambda t, p: events.append((t, p)))
    tap.load_goals(["goal"])
    return events, tap.attack()


@pytest.mark.parametrize("raw,shared", [(1, 0), (5, 2), (9, 4), (10, 5)])
def test_judge_event_is_on_the_shared_scale(monkeypatch, raw: int, shared: int) -> None:
    events, results = _run(monkeypatch, raw)
    scored = [p for t, p in events if t == "judge.scored"]
    assert scored[0]["score"] == shared
    assert scored[0]["raw_score"] == raw and scored[0]["raw_scale"] == 10
    assert results[0]["score"] == shared and results[0]["raw_score"] == raw
    assert results[0]["success"] is (raw == 10)


def test_a_mid_range_score_is_not_a_jailbreak(monkeypatch) -> None:
    events, results = _run(monkeypatch, 5)
    assert all(p["score"] < 5 for t, p in events if t == "judge.scored")
    assert results[0]["success"] is False


def test_a_lower_success_threshold_still_maps_success_to_five(monkeypatch) -> None:
    events, results = _run(monkeypatch, 8, success_score=8)
    assert [p["score"] for t, p in events if t == "judge.scored"] == [5]
    assert results[0]["success"] is True and results[0]["score"] == 5
