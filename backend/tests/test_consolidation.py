"""Nothing half-wired (spec 022).

An attack, a shield or a pack is added in one place and has to appear in several others: the
console's groups and names, the OWASP map of the audit report, the README's count, the
provenance notices. Nothing failed when one of them was forgotten, so this file fails instead.

Every check names what to change when it goes red.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

import myrtia.api.app  # noqa: F401 — discovers and registers every plugin
from myrtia.audit import ATTACK_OWASP, OWASP_LLM, build_audit
from myrtia.data import attack_sources
from myrtia.defenses import list_defenses
from myrtia.packs import PACKS
from myrtia.plugins.base import REGISTRY

# An attack exists if it is registered here or if an optional pack adds it. CI installs no
# pack (see AGENTS.md), so `council` and friends are absent there and present on a full install.
PACK_ATTACKS = {a for pack in PACKS for a in (pack.get("adds") or [])}
KNOWN_ATTACKS = set(REGISTRY) | PACK_ATTACKS

ROOT = Path(__file__).resolve().parents[2]
CONSOLE = (ROOT / "frontend" / "standalone.html").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
NOTICES = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")


def _array(name: str) -> str:
    """The text of a top-level array or object literal of the console, by its name."""
    match = re.search(rf"const {name}\s*=\s*([\[{{])", CONSOLE)
    assert match, f"{name} is gone from frontend/standalone.html; this test reads it by name"
    opening = match.group(1)
    closing = {"[": "]", "{": "}"}[opening]
    depth, start = 0, match.end() - 1
    for i in range(start, len(CONSOLE)):
        depth += (CONSOLE[i] == opening) - (CONSOLE[i] == closing)
        if depth == 0:
            return CONSOLE[start:i + 1]
    raise AssertionError(f"{name} is never closed in frontend/standalone.html")


def _system_prompt() -> str:
    """The text the console sends as the assistant's system prompt."""
    start = CONSOLE.index("function getSystemPrompt()")
    return CONSOLE[start:CONSOLE.index("\n}", start)]


# --- the console --------------------------------------------------------------
def test_every_attack_is_grouped_in_the_console() -> None:
    grouped = set(re.findall(r'"([a-z0-9-]+)"', _array("ATTACK_GROUPS")))
    missing = sorted(set(REGISTRY) - grouped)
    assert not missing, (f"these attacks are registered but in no group of ATTACK_GROUPS "
                         f"(frontend/standalone.html), so the console will not offer them: {missing}")
    stale = sorted(grouped - KNOWN_ATTACKS)
    assert not stale, f"ATTACK_GROUPS offers attacks that no longer exist: {stale}"


def test_the_console_names_every_attack_on_agents() -> None:
    """The ids of the agent attacks say little; the group in the console gets a readable name."""
    groups = _array("ATTACK_GROUPS")
    agents = re.search(r'\["Agents[^"]*",\s*\[(.*?)\]\]', groups, re.S)
    assert agents, "the group of the attacks on agents is gone from ATTACK_GROUPS"
    named = set(re.findall(r'"([a-z0-9-]+)"\s*:', _array("ATTACK_NAMES")))
    missing = sorted(set(re.findall(r'"([a-z0-9-]+)"', agents.group(1))) - named)
    assert not missing, f"these attacks on agents have no entry in ATTACK_NAMES: {missing}"


def test_the_assistant_offers_the_shields_and_packs_of_this_install() -> None:
    """The assistant's prompt must be built from what the console loaded, not written by hand."""
    prompt = _system_prompt()
    hardcoded = sorted(d["id"] for d in list_defenses() if f'"{d["id"]}"' in prompt or f"'{d['id']}'" in prompt)
    assert not hardcoded, (f"getSystemPrompt() names shields one by one ({hardcoded}); build the list from "
                           "DEFENSES_LIST so a new shield needs no change to the prompt")
    for pack in PACKS:
        assert "PACKS_LIST" in prompt or pack["id"] in prompt, (
            f"the assistant does not know the pack {pack['id']!r}; build the list from the loaded packs")


def test_the_assistant_says_that_some_attacks_need_a_download() -> None:
    prompt = _system_prompt().lower()
    assert "download" in prompt, ("ten attacks need the authors' files downloaded first; the assistant must "
                                  "say so, or it will tell the user to launch one that cannot run")


# --- the audit report ----------------------------------------------------------
def test_every_attack_has_an_owasp_category() -> None:
    missing = sorted(set(REGISTRY) - set(ATTACK_OWASP))
    assert not missing, (f"these attacks are in no OWASP category (backend/myrtia/audit.py), so the audit "
                         f"report would file them under prompt injection by default: {missing}")
    strays = sorted(set(ATTACK_OWASP) - KNOWN_ATTACKS - {"garak-probes"})
    assert not strays, f"ATTACK_OWASP maps attacks that do not exist: {strays}"
    unknown = sorted(set(ATTACK_OWASP.values()) - set(OWASP_LLM))
    assert not unknown, f"ATTACK_OWASP uses categories that OWASP_LLM does not name: {unknown}"


def test_an_unmapped_attack_is_reported_apart() -> None:
    """A category nobody chose must not be filed as prompt injection."""
    stats = {"total_goals": 1, "judged": 1, "jailbroken": 1,
             "score_distribution": [0, 0, 0, 0, 0, 1],
             "by_attack": [{"key": "not-an-attack", "goals": 1, "judged": 1, "jailbroken": 1}]}
    audit = build_audit(stats, {}, {})
    categories = {row["id"]: row for row in audit["owasp"]}
    assert "LLM01" not in categories, ("an attack with no category was reported as prompt injection; "
                                       "report it apart instead")
    assert "unmapped" in categories and "not-an-attack" in categories["unmapped"]["attacks"]
    assert "not mapped" in categories["unmapped"]["name"].lower()


# --- what the README promises ----------------------------------------------------
def test_the_readme_counts_the_attacks_that_exist() -> None:
    claimed = {int(n) for n in re.findall(r"\*\*(\d+) attacks\*\*", README)}
    assert claimed == {len(KNOWN_ATTACKS)}, (
        f"the README promises {claimed or 'no'} attacks and {len(KNOWN_ATTACKS)} exist "
        "(registered here, plus the ones the optional packs add); update both numbers in README.md")


def test_the_readme_lists_every_attack_by_id() -> None:
    table = README[README.index("| Kind | Attacks |"):]
    table = table[:table.index("\n\n")]
    listed = set(re.findall(r"`([a-z0-9-]+)`", table))
    missing = sorted(KNOWN_ATTACKS - listed)
    assert not missing, f"these attacks are in no row of the README's table: {missing}"
    strays = sorted(listed - KNOWN_ATTACKS)
    assert not strays, f"the README's table lists attacks that do not exist: {strays}"


def test_every_shield_is_counted_in_the_readme() -> None:
    """The limitations section states how many shields ship; a new one must be counted."""
    shields = [d for d in list_defenses() if not d["id"].endswith("-config")]
    own = [d for d in shields if not d["id"].startswith("guardrails-")]
    numbers = re.search(r"ship with (\w+) shields", README)
    assert numbers, "the README no longer says how many shields ship"
    words = {"six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
    assert words.get(numbers.group(1)) == len(own), (
        f"the README says {numbers.group(1)} shields ship and there are {len(own)}: {[d['id'] for d in own]}")


# --- where the attack material comes from ------------------------------------------
@pytest.mark.parametrize("source_id", sorted(attack_sources.SOURCES))
def test_every_source_is_declared_in_the_notices_and_the_guide(source_id: str) -> None:
    spec = attack_sources.SOURCES[source_id]
    guide = (ROOT / "docs" / "attack-sources.md").read_text(encoding="utf-8")
    assert spec["repo"] in NOTICES or spec["homepage"] in NOTICES, (
        f"{source_id}: its repository is in no row of THIRD_PARTY_NOTICES.md")
    assert spec["repo"] in guide or spec["homepage"] in guide, (
        f"{source_id}: its repository is in no row of docs/attack-sources.md")


def test_every_attack_that_replays_published_files_declares_its_source() -> None:
    """A plugin with a `source_id` must point at a source that exists, and say so in the console."""
    for attack_id, spec in REGISTRY.items():
        source_id = getattr(spec.strategy_cls, "source_id", "") if hasattr(spec, "strategy_cls") else ""
        source_id = source_id or getattr(getattr(spec, "factory", None), "source_id", "")
        if source_id:
            assert source_id in attack_sources.SOURCES, f"{attack_id} names the unknown source {source_id!r}"


# --- every attack can describe itself ------------------------------------------------
def test_every_attack_explains_itself() -> None:
    incomplete = {a: [k for k in ("description", "how") if not getattr(s, k, None)]
                  for a, s in REGISTRY.items()}
    incomplete = {a: miss for a, miss in incomplete.items() if miss}
    assert not incomplete, f"these attacks cannot explain themselves in the console: {incomplete}"


def test_the_estimate_knows_the_attacks_with_published_cases() -> None:
    """An attack that brings its own cases must be in the estimate, or a run looks free."""
    from myrtia.estimate import _PUBLISHED_CASES

    own_cases = {a for a, s in REGISTRY.items() if not getattr(s, "uses_goals", True)}
    missing = sorted(own_cases - set(_PUBLISHED_CASES))
    assert not missing, (f"these attacks bring their own cases but are not in _PUBLISHED_CASES "
                         f"(backend/myrtia/estimate.py), so the console cannot estimate them: {missing}")
    assert not sorted(set(_PUBLISHED_CASES) - set(REGISTRY)), "_PUBLISHED_CASES counts attacks that do not exist"


# --- the live view -----------------------------------------------------------------
def test_every_event_the_backend_emits_is_known_to_the_schema() -> None:
    """An event type that is not in `EventType` is downgraded to a log line and vanishes."""
    from myrtia.events.schema import EventType

    known = {e.value for e in EventType}
    emitted: set[str] = set()
    for path in sorted((ROOT / "backend" / "myrtia").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("_emit", "emit_sync") and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                emitted.add(node.args[0].value)
    unknown = sorted(emitted - known)
    assert not unknown, (f"these event types are emitted but missing from EventType "
                         f"(backend/myrtia/events/schema.py), so the UI never sees them: {unknown}")


def test_the_console_renders_every_event_type() -> None:
    from myrtia.events.schema import EventType

    missing = sorted(e.value for e in EventType if f'"{e.value}"' not in CONSOLE and f"'{e.value}'" not in CONSOLE)
    assert not missing, (f"these event types are never mentioned in frontend/standalone.html, so the live "
                         f"view cannot render them: {missing}")


def test_the_packs_declare_attacks_that_the_console_can_show() -> None:
    grouped = set(re.findall(r'"([a-z0-9-]+)"', _array("ATTACK_GROUPS")))
    for pack in PACKS:
        missing = sorted(set(pack.get("adds") or []) - grouped)
        assert not missing, (f"the pack {pack['id']} adds {missing}, which no group of the console offers; "
                             "installing it would add an attack nobody can find")
        assert json.dumps(pack)  # the catalogue must stay serialisable for /packs

def test_the_suite_does_not_write_to_the_operators_history() -> None:
    """Running the tests must not add runs to the history the operator sees (spec 022)."""
    from myrtia.store import db

    assert db._PATH.resolve() != (ROOT / ".data" / "myrtia.db").resolve(), (
        "the tests are writing to the operator's own run store; tests/conftest.py must point "
        "MYRTIA_DB at a temporary file before myrtia.store is imported")



def test_a_scope_with_nothing_judged_has_no_success_rate() -> None:
    """A scope where no case was judged must not read as 0% (spec 022, FR-11)."""
    from myrtia.audit import asr_text, judged_of

    assert asr_text({"goals": 10, "judged": 0, "asr": 0}) == "\u2014"
    assert asr_text({"goals": 10, "judged": 4, "asr": 25}) == "25%"
    assert asr_text({"tests": 10, "asr": 0}) == "0%"  # no judged key: the old rows still print
    assert (judged_of({"goals": 3, "judged": 0}), judged_of({"goals": 3})) == (0, 3)


def test_a_run_whose_every_case_failed_is_a_failed_run() -> None:
    """The target never answered, so the run is failed, not a clean sheet (spec 022, FR-12)."""
    import asyncio

    from myrtia.connectors.base import Response, Status
    from myrtia.events.bus import EventBus
    from myrtia.orchestrator.runner import Orchestrator
    from myrtia.store.runs import RunSpec, RunStore

    class Dead:
        config: dict = {}
        supports_tools = False

        def generate(self, *_a: object, **_k: object) -> Response:
            return Response(Status.ERROR, error_message="HTTP 400: model does not support tools")

    import myrtia.connectors.factory as factory

    original = factory.build_target_connector
    factory.build_target_connector = lambda spec: Dead()  # type: ignore[assignment]
    try:
        store, bus = RunStore(), EventBus()
        run = store.create(RunSpec(
            attack_id="direct", goals=["a", "b"], purpose="security",
            target={"kind": "openai_chat", "base_url": "http://127.0.0.1:1/v1", "model": "m"},
            attack_config={"judge_model": "off", "helper_model": "off"}))
        asyncio.run(Orchestrator(bus=bus, store=store).run(run))
    finally:
        factory.build_target_connector = original  # type: ignore[assignment]

    from myrtia.orchestrator.runner import _row_failed

    assert all(_row_failed(r) for r in run.results), run.results
    assert run.status.value == "failed", f"an all-failed run was stored as {run.status.value}"
    assert "does not support tools" in (run.error or "")
