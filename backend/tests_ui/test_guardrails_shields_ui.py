"""Steps for features/guardrails_shields.feature: the shield picker and its live events."""
from __future__ import annotations

from importlib import metadata

import pytest
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("features/guardrails_shields.feature")


@given("the guardrails library is installed")
def library() -> None:
    try:
        metadata.version("openai-guardrails")
    except metadata.PackageNotFoundError:
        pytest.skip("needs the guardrails extra")
    try:  # present is not the same as usable: it brings native extensions
        import guardrails  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"the guardrails library is installed but cannot be imported here: {exc}")


@given("the backend reports the guardrails library as missing")
def library_missing(ui: Page) -> None:
    ui.evaluate("""() => DEFENSES_LIST.forEach(d => { if (d.id.startsWith("guardrails-")) {
        d.available = false; d.install = "uv run --extra guardrails myrtia"; } })""")


@when("I open the shield picker")
def open_picker(ui: Page) -> None:
    ui.locator("#gAddShield").click()
    expect(ui.locator("#gtool")).to_be_visible()


def _row(ui: Page, shield: str):
    return ui.locator("#gtool label.gtool-row", has_text=shield).locator("input[data-did]")


@when(parsers.re(r'I add the "(?P<shield>[^"]+)" shield with the keywords "(?P<words>[^"]*)"'))
def add_shield(ui: Page, shield: str, words: str) -> None:
    open_picker(ui)
    _row(ui, shield).check()
    ui.locator("#gtool").get_by_label("Keywords (one per line) *").fill(words)
    ui.locator("#gtool").get_by_role("button", name="Done").click()


@then(parsers.parse('the live view shows that "{check}" blocked the prompt'))
def live_block(ui: Page, check: str) -> None:
    event = ui.locator("#stream .ev.defense.blocked").first
    # The first guardrails check of the process imports its library while the launch is
    # held: on a cold, busy machine that is well past the default five seconds, and a
    # timeout here reads as "the shield never fired" when the shield had not loaded yet.
    expect(event).to_contain_text(check, timeout=60_000)
    expect(event).to_contain_text("matched simulated", ignore_case=True)


@then(parsers.parse('the run header counts the turns blocked by "{shield}"'))
def header(ui: Page, shield: str) -> None:
    expect(ui.locator("#rhCounts")).to_contain_text(f"{shield} blocked")


@then(parsers.parse('I am told the launch failed because of "{word}"'))
def launch_failed(ui: Page, word: str) -> None:
    expect(ui.get_by_text("Launch failed:")).to_contain_text(word)


@then(parsers.parse('"{shield}" cannot be chosen'))
def not_choosable(ui: Page, shield: str) -> None:
    expect(_row(ui, shield)).to_be_disabled()


@then("the picker shows how to install the library")
def install_hint(ui: Page) -> None:
    expect(ui.locator("#gtool")).to_contain_text("--extra guardrails")
