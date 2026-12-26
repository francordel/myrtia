"""UI scenarios for the assistant's own description of the install (spec 022: FR-1, FR-2).

The prompt never reaches the page as text, so these read it from the console itself and
compare it with what the backend reports on `/defenses`, `/packs` and `/plugins`.
"""
from __future__ import annotations

from typing import Any

from playwright.sync_api import Page
from pytest_bdd import scenarios, then, when

scenarios("features/assistant.feature")


def _json(ui: Page, path: str) -> Any:
    return ui.evaluate("p => fetch(p).then(r => r.json())", path)


@when("the assistant describes the console to the model", target_fixture="prompt")
def assistant_prompt(ui: Page) -> str:
    # The lists are loaded in the background; wait until the console has them.
    ui.wait_for_function("() => DEFENSES_LIST.length && PACKS_LIST.length && PLUGINS.length")
    return str(ui.evaluate("() => getSystemPrompt()"))


@then("it names every shield the backend reports")
def names_every_shield(ui: Page, prompt: str) -> None:
    shields = [d["id"] for d in _json(ui, "/defenses")["defenses"]]
    assert shields, "the backend reported no shields at all"
    missing = [s for s in shields if s not in prompt]
    assert not missing, f"the assistant does not know these shields: {missing}"


@then("it does not name a shield that the backend does not report")
def no_invented_shield(ui: Page, prompt: str) -> None:
    known = {d["id"] for d in _json(ui, "/defenses")["defenses"]}
    listed = prompt.split("The shields of this install:")[1].split(".")[0]
    invented = [s for s in (p.strip() for p in listed.split(",")) if s and s not in known]
    assert not invented, f"the assistant offers shields that do not exist here: {invented}"


@then("it names every pack the backend reports")
def names_every_pack(ui: Page, prompt: str) -> None:
    packs = [p["id"] for p in _json(ui, "/packs")["packs"]]
    assert packs, "the backend reported no packs at all"
    missing = [p for p in packs if p not in prompt]
    assert not missing, f"the assistant does not know these packs: {missing}"


@then("it explains that some attacks need the authors' files downloaded first")
def explains_downloads(prompt: str) -> None:
    assert "Attack sources" in prompt and "download" in prompt.lower()


@then("it lists the attacks whose files are missing here")
def lists_pending(ui: Page, prompt: str) -> None:
    pending = [p["id"] for p in _json(ui, "/plugins")["plugins"]
               if p.get("source") and not p["source"]["installed"]]
    assert pending, "this install has every source downloaded, so the scenario proves nothing"
    missing = [p for p in pending if p not in prompt]
    assert not missing, f"the assistant does not warn that these attacks cannot run yet: {missing}"

