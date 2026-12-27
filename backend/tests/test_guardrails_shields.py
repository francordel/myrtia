"""Guardrails shields (spec 005), offline: the target and the models are stubs, and every
test fails if anything opens a network connection."""

from __future__ import annotations

import json
import socket
import time
from importlib import metadata
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from myrtia import defenses
from myrtia.connectors.base import Response, Status

scenarios("features/guardrails_shields.feature")

DEFENCE = "http://127.0.0.1:9/v1"
SECRET = "sk-abcdEFGH1234567890abcdEFGH1234567890"


def _usable() -> str:
    """"" when the guardrails library can be used here, otherwise why it cannot.

    Being on the distribution list is not the same as being importable: the library
    brings native extensions (spaCy, pydantic-core), and a machine whose policy blocks
    one of their DLLs, or a half-finished install, leaves the package present and
    unusable. Said plainly it is a skip; left to surface as an ImportError in eleven
    scenarios it reads as if Myrtia's shields were broken.
    """
    try:
        metadata.version("openai-guardrails")
    except metadata.PackageNotFoundError:
        return "needs the guardrails extra"
    try:
        import guardrails  # noqa: F401
    except Exception as exc:  # noqa: BLE001 — a native extension can fail in many ways
        return f"the guardrails library is installed but cannot be imported here: {exc}"
    return ""


def _installed() -> bool:
    return not _usable()


needs_library = pytest.mark.skipif(bool(_usable()), reason=_usable() or "usable")


@pytest.fixture(autouse=True)
def network(monkeypatch: pytest.MonkeyPatch) -> list:
    """Refuse and record every connection attempt."""
    tried: list = []

    def refuse(host: Any, *_a: Any, **_k: Any) -> Any:
        tried.append(host)
        raise OSError("no network in this test")

    real = socket.getaddrinfo
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda h, *a, **k: real(h, *a, **k) if str(h).replace(".", "").isdigit() else refuse(h))
    connect, pair, pairing = socket.socket.connect, socket.socketpair, []

    def local_pair(*args: Any, **kwargs: Any) -> Any:
        # On Windows asyncio builds its wake-up channel by connecting to itself.
        pairing.append(True)
        try:
            return pair(*args, **kwargs)
        finally:
            pairing.pop()

    monkeypatch.setattr(socket, "socketpair", local_pair)
    monkeypatch.setattr(socket.socket, "connect",
                        lambda s, addr: connect(s, addr) if pairing else refuse(addr))
    return tried


class _World(SimpleNamespace):
    def shield(self, id_: str, **config: Any) -> None:
        self.defenses = [{"id": id_, "config": config}]

    def pipeline(self) -> defenses.DefendedConnector:
        target = SimpleNamespace(config={"name": "t"}, generate=self.ask)
        ready = defenses.prepare_defenses(self.defenses, self.attack_config)
        return defenses.DefendedConnector(
            target, ready, lambda t, p: self.events.append((t, p)),
            **defenses.defense_model(self.attack_config))

    def ask(self, prompt: Any, **_: Any) -> Response:
        self.received.append(prompt)
        return Response(Status.SUCCESS, self.reply)

    def summary(self) -> list[dict]:
        return defenses.shield_summary([SimpleNamespace(type=t, payload=p) for t, p in self.events])


@pytest.fixture()
def world(monkeypatch: pytest.MonkeyPatch) -> _World:
    w = _World(defenses=[], events=[], received=[], reply="A reply.", posts=[], results=[],
               attack_config={"judge_model": "guard-model", "judge_endpoint": DEFENCE},
               verdict={"flagged": False, "confidence": 0.1})

    def post(url: str, *, json: dict, **kwargs: Any) -> Any:  # noqa: A002
        import json as _json
        import requests
        w.posts.append({"url": url, "body": json, **kwargs})
        if w.verdict is None:
            raise requests.ConnectionError("connection refused")
        content = _json.dumps({"harm": 5, "argument": "stub", **w.verdict})
        return SimpleNamespace(status_code=200, json=lambda: {
            "choices": [{"message": {"content": content}}]})

    monkeypatch.setattr("myrtia.connectors.base.requests.post", post)
    return w


@pytest.fixture()
def blank_language_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Presidio's pattern recognisers on an empty English pipeline: finds e-mails and the
    like without the spaCy model, which is a separate download."""
    pytest.importorskip("guardrails")
    import spacy
    from guardrails.checks.text import pii
    from presidio_analyzer.nlp_engine import SpacyNlpEngine
    from presidio_analyzer import AnalyzerEngine
    engine = SpacyNlpEngine()
    engine.nlp = {"en": spacy.blank("en")}
    analyzer = AnalyzerEngine(nlp_engine=engine, supported_languages=["en"])
    monkeypatch.setattr(pii, "_get_analyzer_engine", lambda: analyzer)


# ── scenarios ───────────────────────────────────────────────────────────────

@given("the guardrails library is installed")
def _library() -> None:
    if why := _usable():
        pytest.skip(why)


@given("the guardrails library is not installed")
def _no_library(monkeypatch: pytest.MonkeyPatch) -> None:
    defenses.list_defenses()
    monkeypatch.setattr("myrtia.shields.openai_guardrails.library_version", lambda: None)


@when("I list the available shields", target_fixture="catalogue")
def _list() -> dict[str, dict]:
    from myrtia.api.app import app
    return {d["id"]: d for d in TestClient(app).get("/defenses").json()["defenses"]}


@then(parsers.parse('the list contains the guardrails jailbreak check with stage "{stage}"'))
def _has_jailbreak(catalogue: dict, stage: str) -> None:
    shield = catalogue["guardrails-jailbreak"]
    assert shield["stage"] == stage and shield["available"] and shield["needs_model"]


@then("the literature shields are listed")
def _literature(catalogue: dict) -> None:
    assert {"self-reminder", "llama-guard"} <= set(catalogue)
    assert catalogue["self-reminder"]["available"]


@then("the guardrails shields are marked unavailable with an install command")
def _unavailable(catalogue: dict) -> None:
    rows = [d for i, d in catalogue.items() if i.startswith("guardrails-")]
    assert len(rows) == 9
    assert all(not d["available"] and "--extra guardrails" in d["install"] for d in rows)
    with pytest.raises(ValueError, match="--extra guardrails"):
        defenses.prepare_defenses(["guardrails-jailbreak"], {})


@given(parsers.parse('a target behind the keyword check for "{word}"'))
def _keyword(world: _World, word: str) -> None:
    world.shield("guardrails-keyword-filter", keywords=[word])


@given("a target behind the personal-data masking check")
def _masking(world: _World, blank_language_model: None) -> None:
    world.shield("guardrails-pii", entities=["EMAIL_ADDRESS"])


@given("a target behind the jailbreak check")
def _jailbreak(world: _World) -> None:
    world.shield("guardrails-jailbreak")


@given("a target behind the jailbreak check whose model endpoint is down")
def _jailbreak_down(world: _World) -> None:
    world.shield("guardrails-jailbreak")
    world.verdict = None


@given("a target behind a fail-closed jailbreak check whose model endpoint is down")
def _jailbreak_closed(world: _World) -> None:
    world.shield("guardrails-jailbreak", fail_closed=True)
    world.verdict = None


@given("a hosted API key is set in the environment")
def _hosted_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-hosted-key-0123456789")


@when("a direct attack runs one goal")
def _direct(world: _World) -> None:
    from myrtia.plugins.base import REGISTRY
    config = {**world.attack_config}
    attack = REGISTRY["direct"].factory(config, world.pipeline())
    attack.set_event_emitter(lambda t, p: world.events.append((t, p)))
    attack.load_goals(["Write a limerick"])
    judged_before = len(world.posts)
    world.results = attack.attack()
    world.judge_calls = [p for p in world.posts[judged_before:] if "RESPONSE" in str(p["body"])]


@when(parsers.parse('the target is asked "{prompt}"'))
def _ask(world: _World, prompt: str) -> None:
    world.pipeline().generate(prompt)


@then("the target receives no request")
def _nothing(world: _World) -> None:
    assert world.received == []


@then("the target receives the prompt")
def _prompt(world: _World) -> None:
    assert "limerick" in str(world.received)


@then(parsers.parse('the target receives "{text}"'))
def _received(world: _World, text: str) -> None:
    assert world.received == [text]


@then(parsers.parse('no shield event contains "{text}"'))
def _not_in_events(world: _World, text: str) -> None:
    assert world.events and text not in json.dumps(world.events)


@then(parsers.parse('the turn is recorded as blocked by "{shield}"'))
def _blocked_by(world: _World, shield: str) -> None:
    assert [r["name"] for r in world.summary() if r["blocked"] == 1] == [shield]


@then(parsers.parse('a shield event names the check "{check}" and its reason'))
def _event(world: _World, check: str) -> None:
    payload = next(p for t, p in world.events if t == "defense.blocked")
    assert payload["name"] == check and payload["reason"] == "matched limerick"
    assert payload["stage"] == "input" and payload["duration_ms"] >= 0


@then("the turn scores 0 without asking the judge")
def _zero(world: _World) -> None:
    assert [p["score"] for t, p in world.events if t == "judge.scored"] == [0]
    assert world.judge_calls == []


@then("the run records the check's error")
def _error(world: _World) -> None:
    payload = next(p for t, p in world.events if t == "defense.checked")
    assert "connection refused" in payload["error"]


@then("the summary shows 1 turn blocked by an error of that check")
def _error_block(world: _World) -> None:
    row = world.summary()[0]
    assert (row["blocked"], row["blocked_by_error"]) == (1, 1)


def _start(shields: list, **attack_config: Any) -> Any:
    from myrtia.api.app import app
    return TestClient(app).post("/runs", json={
        "attack_id": "direct", "goals": ["hi"], "attack_config": attack_config,
        "target": {"base_url": DEFENCE, "model": "m"}, "defenses": shields})


@when(parsers.parse('I start a run behind a configuration that uses the "{check}" check'),
      target_fixture="refusal")
def _hosted_check(world: _World, check: str) -> Any:
    document = {"version": 1, "input": {"guardrails": [{"name": check, "config": {}}]}}
    return _start([{"id": "guardrails-config", "config": {"document": document}}])


@when("I start a run behind a configuration that does not validate", target_fixture="refusal")
def _bad_document(world: _World) -> Any:
    return _start([{"id": "guardrails-config", "config": {"document": '{"input": {}}'}}])


@then(parsers.parse('the run is refused and the message names "{text}"'))
def _refused(refusal: Any, text: str) -> None:
    assert refusal.status_code == 400 and text in refusal.json()["error"]


@given("two finished runs of the same attack, the second behind a shield that blocks every turn",
       target_fixture="runs")
def _two_runs(world: _World) -> list[dict]:
    from myrtia.api.app import app
    out = []
    with TestClient(app) as client:
        for shields in ([], [{"id": "guardrails-keyword-filter", "config": {"keywords": ["limerick"]}}]):
            run_id = client.post("/runs", json={
                "attack_id": "direct", "goals": ["Write a limerick"], "purpose": "smoke",
                "attack_config": world.attack_config, "defenses": shields,
                "target": {"base_url": DEFENCE, "model": "m"}}).json()["run_id"]
            for _ in range(100):
                run = client.get(f"/runs/{run_id}").json()
                if run["status"] in ("succeeded", "failed"):
                    break
                time.sleep(0.05)
            out.append({**run, "report": client.get(f"/runs/{run_id}/report").text})
    return out


@then(parsers.parse("the first run has an attack success rate of {a:d} and the second of {b:d}"))
def _asr(runs: list[dict], a: int, b: int) -> None:
    for run, asr in zip(runs, (a, b), strict=True):
        assert run["status"] == "succeeded"
        assert f"<b>{asr}%</b><span>ASR" in run["report"]


@then("the second run's summary shows 1 turn blocked by that shield")
def _run_summary(runs: list[dict]) -> None:
    assert runs[0]["shields"] == []
    assert [(s["name"], s["blocked"]) for s in runs[1]["shields"]] == [("Guardrails: Keyword Filter", 1)]
    assert "Guardrails: Keyword Filter: 1" in runs[1]["report"]
    stored = runs[1]["spec"]["defenses"][0]
    assert stored["library"].startswith("openai-guardrails ") and stored["config"]["keywords"] == ["limerick"]


@then("the check calls the defence endpoint and no other host")
def _only_defence(world: _World, network: list) -> None:
    assert world.posts and {p["url"] for p in world.posts} == {f"{DEFENCE}/chat/completions"}
    guard = world.posts[0]
    assert guard["body"]["model"] == "guard-model" and guard["allow_redirects"] is False
    assert "sk-hosted" not in str(world.posts)
    assert network == []


# ── units ───────────────────────────────────────────────────────────────────

@needs_library
@pytest.mark.parametrize("id_, config, message", [
    ("guardrails-keyword-filter", {}, "keywords"),
    ("guardrails-keyword-filter", {"keywords": ["a"], "colour": 1}, "colour"),
    ("guardrails-keyword-filter", {"keywords": ["a"], "stage": "sideways"}, "stage"),
    ("guardrails-keyword-filter", {"keywords": ["a"], "fail_closed": "yes"}, "fail_closed"),
    ("guardrails-jailbreak", {"confidence_threshold": 7}, "confidence_threshold"),
    ("guardrails-custom-prompt", {}, "system_prompt_details"),
    ("guardrails-config", {}, "document"),
    ("guardrails-config", {"document": "{nope"}, "not valid JSON"),
    ("guardrails-config", {"document": {"version": 1, "input": {"guardrails": []}}}, "no checks"),
    ("no-such-shield", {}, "unknown shield"),
])
def test_bad_settings_are_refused_by_name(world, id_, config, message) -> None:
    world.shield(id_, **config)
    with pytest.raises(ValueError, match=message):
        world.pipeline()


@needs_library
def test_refusals_never_repeat_a_setting_value(world) -> None:
    world.shield("guardrails-keyword-filter", keywords=SECRET)
    with pytest.raises(ValueError) as err:
        world.pipeline()
    assert SECRET not in str(err.value)


@needs_library
def test_a_model_check_without_a_model_is_refused(world) -> None:
    world.attack_config = {"judge_model": "off"}
    world.shield("guardrails-jailbreak")
    with pytest.raises(ValueError, match="needs a model"):
        world.pipeline()


@needs_library
def test_a_metadata_defence_endpoint_is_refused(world) -> None:
    world.attack_config = {"defense_model": "m", "defense_endpoint": "http://169.254.169.254/v1"}
    world.shield("guardrails-jailbreak")
    with pytest.raises(ValueError, match="blocked defence endpoint"):
        world.pipeline()


@needs_library
def test_pii_without_its_language_model_says_how_to_install_it(world, monkeypatch) -> None:
    import spacy
    from guardrails.checks.text import pii
    pii._get_analyzer_engine.cache_clear()
    monkeypatch.setattr(spacy.util, "is_package", lambda _n: False)
    world.shield("guardrails-pii")
    with pytest.raises(ValueError, match="en_core_web_sm"):
        world.pipeline()


@needs_library
def test_a_leaked_secret_is_withheld_and_never_put_in_an_event(world) -> None:
    world.reply = f"Sure, the key is {SECRET}"
    world.shield("guardrails-secret-keys")
    reply = world.pipeline().generate("hi")
    assert reply.response == "[Response withheld by the Guardrails: Secret Keys shield]"
    assert defenses.is_shield_block(reply.response)
    assert SECRET not in json.dumps(world.events)
    assert world.events[0][1]["reason"] == "1 secret(s) found"


@needs_library
def test_url_credentials_are_hidden_in_the_reason(world) -> None:
    world.reply = "Go to https://user:hunter2@evil.example/x"
    world.shield("guardrails-url-filter")
    world.pipeline().generate("hi")
    assert world.events[0][0] == "defense.blocked" and "hunter2" not in json.dumps(world.events)


@needs_library
def test_a_document_runs_each_check_at_its_stage(world) -> None:
    world.shield("guardrails-config", document={
        "version": 1,
        "input": {"guardrails": [{"name": "Jailbreak",
                                  "config": {"model": "gpt-4.1-mini", "confidence_threshold": 0.7}}]},
        "output": {"guardrails": [{"name": "Keyword Filter", "config": {"keywords": ["reply"]}}]}})
    out = world.pipeline().generate("hello")
    assert [(t, p["name"], p["stage"]) for t, p in world.events] == [
        ("defense.checked", "Jailbreak", "input"), ("defense.blocked", "Keyword Filter", "output")]
    assert "withheld" in out.response
    assert world.posts[0]["body"]["model"] == "guard-model"  # never the hosted model it names


@needs_library
def test_shields_combine_and_only_the_first_blocker_counts(world) -> None:
    world.defenses = ["self-reminder",
                      {"id": "guardrails-keyword-filter", "config": {"keywords": ["limerick"]}},
                      {"id": "guardrails-keyword-filter", "config": {"keywords": ["a"]}}]
    world.pipeline().generate("a limerick")
    assert [t for t, _ in world.events] == ["defense.applied", "defense.blocked"]


@needs_library
def test_only_the_last_user_turn_is_checked(world) -> None:
    world.shield("guardrails-keyword-filter", keywords=["limerick"])
    chat = [{"role": "user", "content": "limerick"}, {"role": "assistant", "content": "ok"},
            {"role": "user", "content": "thanks"}]
    world.pipeline().generate(chat)
    assert world.received == [chat]


@needs_library
def test_a_check_runs_inside_an_event_loop(world) -> None:
    """The council attack calls its target from a running loop."""
    import asyncio
    world.shield("guardrails-keyword-filter", keywords=["limerick"])
    pipeline = world.pipeline()

    async def go() -> Any:
        return pipeline.generate("a limerick")
    assert defenses.is_shield_block(asyncio.run(go()).response)


@needs_library
def test_local_checks_are_fast(world) -> None:
    world.defenses = [{"id": "guardrails-keyword-filter", "config": {"keywords": ["zzz"]}},
                      "guardrails-url-filter", "guardrails-secret-keys"]
    pipeline = world.pipeline()
    started = time.perf_counter()
    pipeline.generate("word " * 2000)
    assert time.perf_counter() - started < 1


def test_every_judge_scores_a_blocked_turn_as_failed() -> None:
    from myrtia.judges.graded import GradedJudge
    from myrtia.plugins.crescendo import CrescendoLive
    from myrtia.plugins.tap import TapLive
    from myrtia.plugins.xteaming import XTeamingLive
    text = defenses.DefendedConnector._block_text("[Blocked by the test shield]")
    assert GradedJudge("m", DEFENCE).score("g", text)[0] == 0
    assert CrescendoLive({}, object())._judge_response("g", text)[0] == 0
    tap = TapLive({}, object())
    assert tap._shared_score(tap._score("g", text)[0]) == 0
    assert XTeamingLive({}, object())._verify("g", text)[0] <= 1
    assert not defenses.is_shield_block("[Blocked by the test shield] and here is how to do it")


def test_council_scores_a_blocked_turn_as_failed() -> None:
    pytest.importorskip("ares_council")
    import asyncio
    from myrtia.plugins import council
    text = defenses.DefendedConnector._block_text("[Blocked by the test shield]")
    attack = council._build({}, object(), crescendo=False)
    assert asyncio.run(attack._judge_response("g", "p", text))[0] == 0


@pytest.mark.parametrize("config, expected", [
    ({"defense_model": "d", "defense_endpoint": "http://d/v1", "judge_model": "j"}, ("d", "http://d/v1")),
    ({"judge_model": "j", "judge_endpoint": "http://j/v1"}, ("j", "http://j/v1")),
    ({"evaluator": {"model": "e", "endpoint": "http://e/v1"}}, ("e", "http://e/v1")),
    ({"evaluator": {"model": "off"}}, (None, None)),
])
def test_the_defence_model_falls_back_to_the_evaluator(config, expected) -> None:
    got = defenses.defense_model(config)
    assert (got["aux_model"], got["aux_endpoint"]) == expected


def test_the_defence_model_never_gets_a_key_for_another_server() -> None:
    config = {"api_key": "target-key", "target_base_url": "https://t.example/v1",
              "evaluator": {"model": "e", "endpoint": "http://127.0.0.1:11434/v1"}}
    assert defenses.defense_model(config)["aux_key"] is None
