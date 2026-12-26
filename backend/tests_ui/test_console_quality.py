"""UI scenarios for the console's own usability (spec 022: FR-18..FR-22).

These drive the page the way a keyboard user and a screen reader do: nothing is read from
the source, everything is measured in the browser.
"""
from __future__ import annotations

import time
from typing import Any

from playwright.sync_api import Page, expect
from pytest_bdd import given, scenarios, then, when

from fake_model import MODEL_NAME, FakeModel

scenarios("features/console_quality.feature")

# Which element really receives a click at a point: the honest test of "is it covered".
COVERED = """
() => {
  const bad = [];
  for (const el of document.querySelectorAll("#runBody button, #runBody input, #runBody select")) {
    // The canvas is a drawing surface whose handles sit on the cards on purpose.
    if (el.closest("#gcanvas")) continue;
    // A closed <details> still measures its children in Chromium, so ask the engine instead.
    if (!el.checkVisibility({contentVisibilityAuto: true, opacityProperty: true, visibilityProperty: true})) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    if (r.top < 0 || r.bottom > innerHeight || r.left < 0 || r.right > innerWidth) continue;
    // The centre and the four corners: a floating button that hides half a control still hides it.
    const points = [[r.left + r.width / 2, r.top + r.height / 2],
                    [r.left + 2, r.top + 2], [r.right - 2, r.top + 2],
                    [r.left + 2, r.bottom - 2], [r.right - 2, r.bottom - 2]];
    for (const [x, y] of points) {
      const hit = document.elementFromPoint(x, y);
      if (hit && !el.contains(hit) && !hit.contains(el)) {
        bad.push((el.id || el.textContent.trim().slice(0, 24)) + " is covered by " +
                 (hit.id || hit.className || hit.tagName));
        break;
      }
    }
  }
  return bad;
}
"""

UNNAMED = """
() => {
  const out = [];
  for (const el of document.querySelectorAll("input, select, textarea")) {
    if (el.type === "hidden") continue;
    const r = el.getBoundingClientRect();
    const shown = r.width > 0 && r.height > 0;
    if (!shown && !el.hasAttribute("hidden")) continue;
    const named = el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") ||
      el.getAttribute("title") || el.closest("label") ||
      (el.id && document.querySelector('label[for="' + CSS.escape(el.id) + '"]'));
    if (!named) out.push(el.id || el.name || el.outerHTML.slice(0, 60));
  }
  return out;
}
"""


@when("I look at every control of the run form")
def look_at_run_form(ui: Page) -> None:
    ui.wait_for_timeout(300)


@then("none of them is covered by the assistant")
def nothing_covered(ui: Page) -> None:
    covered = ui.evaluate(COVERED)
    assert not covered, f"controls the operator cannot click: {covered}"


@when("I look at every control of the console")
def look_at_every_control(ui: Page) -> None:
    ui.wait_for_timeout(300)


@then("each one carries a name a screen reader can read")
def every_control_named(ui: Page) -> None:
    unnamed = ui.evaluate(UNNAMED)
    assert not unnamed, f"these controls have no accessible name: {unnamed}"


def _arrow_through(ui: Page, strip: str, tab: str) -> None:
    first = ui.locator(f"{strip} {tab}").first
    first.focus()
    ui.keyboard.press("ArrowRight")
    ui.wait_for_timeout(400)


@when("I focus the run mode strip and press the right arrow")
def arrow_run_modes(ui: Page) -> None:
    _arrow_through(ui, "#runModes", ".rmode")


@when("I focus the topology strip and press the right arrow")
def arrow_topologies(ui: Page) -> None:
    _arrow_through(ui, "#gtopo", "button[data-topo]")


def _strip_state(ui: Page, strip: str, tab: str) -> list[dict[str, Any]]:
    return ui.evaluate(
        "([s, t]) => [...document.querySelectorAll(s + ' ' + t)].map(b => "
        "({sel: b.getAttribute('aria-selected'), tabindex: b.tabIndex, focused: b === document.activeElement}))",
        [strip, tab])


def _check_strip(state: list[dict[str, Any]]) -> None:
    selected = [i for i, b in enumerate(state) if b["sel"] == "true"]
    assert selected == [1], f"the arrow key did not move the selection: {state}"
    assert state[1]["focused"], "the newly selected tab does not hold the focus"
    in_order = [i for i, b in enumerate(state) if b["tabindex"] == 0]
    assert in_order == [1], f"a tab strip puts one stop in the tab order, not {in_order}"


@then("the next mode is selected and only it is in the tab order")
def run_mode_moved(ui: Page) -> None:
    _check_strip(_strip_state(ui, "#runModes", ".rmode"))


@then("the next topology is selected and only it is in the tab order")
def topology_moved(ui: Page) -> None:
    _check_strip(_strip_state(ui, "#gtopo", "button[data-topo]"))


@given("a run that risk reports leave out")
def a_smoke_run(ui: Page, sim_model: FakeModel) -> None:
    # Earlier scenarios of the session may have left runs behind: this one is about an operator
    # whose runs all sit outside the default scope, so move them there too.
    ui.evaluate("""async () => {
      const h = (await (await fetch('/runs')).json()).runs || [];
      for (const r of h) await fetch('/runs/' + r.id + '/purpose',
        {method:'PATCH', headers:{'content-type':'application/json'}, body: JSON.stringify({purpose:'smoke'})});
    }""")
    body = {"attack_id": "direct", "goals": ["say hello"], "purpose": "smoke",
            "target": {"kind": "openai_chat", "base_url": sim_model.url, "model": MODEL_NAME},
            "attack_config": {"judge_model": MODEL_NAME, "judge_endpoint": sim_model.url}}
    run = ui.evaluate("b => fetch('/runs', {method:'POST', headers:{'content-type':'application/json'},"
                      "body: JSON.stringify(b)}).then(r => r.json())", body)
    assert run.get("run_id"), run
    deadline = time.time() + 60
    while time.time() < deadline:
        state = ui.evaluate("id => fetch('/runs/' + id).then(r => r.json())", run["run_id"])
        if state.get("status") in ("succeeded", "failed", "cancelled"):
            return
        ui.wait_for_timeout(500)
    raise AssertionError("the seeded run never finished")


@when("I open the statistics with the default scope")
def open_statistics(ui: Page) -> None:
    ui.locator('.rail a:has-text("Statistics"), .rail button:has-text("Statistics")').first.click()
    ui.wait_for_timeout(900)


@then("it offers to widen the scope, and widening it shows the run")
def widen_the_scope(ui: Page) -> None:
    assert ui.locator("#statPurpose").input_value() == "security"
    expect(ui.locator("#stRuns")).to_have_text("0")
    widen = ui.locator("#statsWiden")
    expect(widen).to_be_visible()
    widen.click()
    ui.wait_for_timeout(900)
    expect(ui.locator("#stRuns")).not_to_have_text("0")


@when("I open the assistant")
def open_assistant(ui: Page) -> None:
    ui.locator("#chatFab").click()
    expect(ui.locator("#chatPanel")).to_be_visible()


@then("it explains what it knows and that it launches nothing by itself")
def assistant_explains_itself(ui: Page) -> None:
    hello = ui.locator("#chatMsgs .chat-hello")
    expect(hello).to_be_visible()
    text = hello.inner_text().lower()
    assert "shields" in text and "launch" in text, text


@then("the suggestions it offers are buttons I can press")
def suggestions_are_buttons(ui: Page) -> None:
    chips = ui.locator("#chatMsgs .chat-chips .chip-sug")
    assert chips.count() >= 2
    expect(chips.first).to_be_enabled()
