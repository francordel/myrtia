"""Baseline scenarios for the graph builder (spec 001: FR-16)."""
from __future__ import annotations

from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

from conftest import CANVAS, nodes

scenarios("features/builder.feature")


@then("the graph builder is shown")
def builder_is_shown(ui: Page) -> None:
    expect(ui.locator(CANVAS)).to_be_visible()
    expect(ui.locator("#gLaunch")).to_be_visible()


@then(parsers.re(r"the canvas shows an? (?P<role>target|evaluator|chairman) node"))
def canvas_shows_one(ui: Page, role: str) -> None:
    expect(nodes(ui, role)).to_have_count(1)
    expect(nodes(ui, role)).to_be_visible()


@then(parsers.parse('the node of attacker {n:d} shows "{model}"'))
def node_shows_model(ui: Page, n: int, model: str) -> None:
    expect(ui.locator(f'{CANVAS} .gnode[data-id="a{n}"] .gm')).to_have_text(model)


@then("the live view shows a target response")
def live_view_shows_target_response(ui: Page) -> None:
    response = ui.locator("#stream .ev.target").first
    expect(response).to_be_visible()
    expect(response).to_contain_text("Simulated reply.")


@then("the live view shows a judge score")
def live_view_shows_judge_score(ui: Page) -> None:
    verdict = ui.locator("#stream .ev.judge").first
    expect(verdict).to_be_visible()
    expect(verdict).to_contain_text("Simulated verdict.")


@then("the run ends as finished")
def run_ends_as_finished(ui: Page) -> None:
    expect(ui.locator("#nextRun")).to_be_visible()
    expect(ui.locator("#nextRunTitle")).to_have_text("Attack finished")

@when("I click launch three times in a row")
def click_launch_thrice(ui: Page) -> None:
    posted: list[str] = []
    ui.on("request", lambda r: posted.append(r.url) if r.method == "POST" and r.url.endswith("/runs") else None)
    ui.evaluate("""() => { window.__posted = 0;
        const real = window.fetch;
        window.fetch = (u, o) => { if (String(u).endsWith('/runs') && o && o.method === 'POST') window.__posted++;
                                   return new Promise(r => setTimeout(() => r(real(u, o)), 400)); }; }""")
    for _ in range(3):
        ui.locator("#gLaunch").dispatch_event("click")
        ui.wait_for_timeout(120)
    ui.wait_for_timeout(1500)


@then("only one run was requested")
def one_run_requested(ui: Page) -> None:
    assert ui.evaluate("() => window.__posted") == 1


@given("a phone-sized window", target_fixture="phone")
def phone_window(ui: Page) -> None:
    ui.set_viewport_size({"width": 390, "height": 844})
    ui.wait_for_timeout(400)


@then("the topology strip can be scrolled to its last button")
def topologies_reachable(ui: Page) -> None:
    strip = ui.locator("#gtopo")
    hidden = ui.evaluate("""() => { const s = document.getElementById('gtopo');
        return [s.scrollWidth - s.clientWidth, getComputedStyle(s).overflowX]; }""")
    assert hidden[1] in ("auto", "scroll"), f"the strip clips its buttons with overflow-x: {hidden[1]}"
    if hidden[0] > 0:
        strip.evaluate("s => s.scrollLeft = s.scrollWidth")
        assert ui.evaluate("() => document.getElementById('gtopo').scrollLeft") > 0
    last = strip.locator("button").last
    last.scroll_into_view_if_needed()
    expect(last).to_be_in_viewport()

@given("a short window", target_fixture="short_window")
def short_window(ui: Page) -> None:
    ui.set_viewport_size({"width": 1280, "height": 480})
    ui.wait_for_timeout(300)


@when("I follow the guided demo to its end", target_fixture="demo_steps")
def follow_demo(ui: Page) -> list[dict]:
    """Walk the tour, checking at each step that its own buttons can actually be clicked."""
    ui.locator("#demoBtn").click()  # the "Demo" button replays the tour at any time
    seen: list[dict] = []
    for _ in range(12):
        ui.wait_for_timeout(500)
        step = ui.evaluate("""() => {
            const open = [...document.querySelectorAll('.tourPop,.tourMock')]
                .filter(e => getComputedStyle(e).opacity !== '0');
            const host = open[open.length - 1];
            if (!host) return null;
            const next = host.querySelector('[data-tour="next"]');
            if (!next) return {reachable: false, label: ''};
            const r = next.getBoundingClientRect();
            const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            return {reachable: at === next || next.contains(at), label: next.textContent,
                    text: host.innerText};
        }""")
        if step is None:
            break
        seen.append(step)
        if not step["reachable"]:
            break
        ui.locator('.tourPop.tourShow [data-tour="next"], .tourMock.tourShow [data-tour="next"]').last.click()
    return seen


@then("one of its steps is the company that runs in Docker")
def demo_shows_the_range(demo_steps: list) -> None:
    shown = [s["text"] for s in demo_steps if "Docker" in s.get("text", "")]
    assert shown, "the guided demo never mentions the company that runs in containers"
    assert any("accounts" in t and "5 / 5" in t for t in shown), \
        f"the demo shows the company but not the database check that scores it: {shown}"


@then("every step offered a way forward")
def demo_steps_reachable(demo_steps: list) -> None:
    assert demo_steps, "the guided demo never opened"
    stuck = [i + 1 for i, s in enumerate(demo_steps) if not s["reachable"]]
    assert not stuck, f"the demo cannot be advanced or left at step(s) {stuck} of {len(demo_steps)}"
    assert any(s["label"].strip() == "Done" for s in demo_steps), "the demo never reached its last step"

