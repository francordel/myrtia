"""UI scenarios for the agent attacks (specs 007, 011 and 014)."""
from __future__ import annotations

from fake_model import MODEL_NAME
from playwright.sync_api import Page, expect
from pytest_bdd import given, parsers, scenarios, then, when

scenarios("features/agent_attacks.feature")


@when(parsers.parse('I select the "{attack}" attack'))
def select_attack(ui: Page, attack: str) -> None:
    ui.locator("#runModes .rmode[data-mode=standard]").click()
    ui.locator("#attack").select_option(attack)


@then("the goal picker is hidden")
def picker_hidden(ui: Page) -> None:
    expect(ui.locator("#goal")).to_be_hidden()
    expect(ui.locator("#libwrap")).to_be_hidden()


@then("the goal picker is visible")
def picker_visible(ui: Page) -> None:
    expect(ui.locator("#goal")).to_be_visible()
    expect(ui.locator("#ownCases")).to_be_hidden()


@then("the form explains that the attack brings its own cases")
def explains_cases(ui: Page) -> None:
    expect(ui.locator("#ownCases")).to_contain_text("brings its own cases")
    expect(ui.locator("#launchSummary")).to_contain_text("built-in cases")


@then("the run counts as a security evaluation")
def purpose_is_security(ui: Page) -> None:
    expect(ui.locator("#runPurpose")).to_have_value("security")


@then("the form says it needs a download first")
def needs_download(ui: Page) -> None:
    expect(ui.locator("#ownCases")).to_contain_text("Needs a download first")


@when("I follow the download hint")
def follow_hint(ui: Page) -> None:
    ui.locator("#ownGet").click()


@then(parsers.parse('the Attack sources section shows "{name}" with a Download button'))
def source_card(ui: Page, name: str) -> None:
    card = ui.locator("#sourcegrid .packcard", has_text=name)
    expect(card).to_be_visible()
    expect(card.get_by_role("button", name="Download")).to_be_enabled()


@when(parsers.parse('I launch the "{attack}" attack on the simulated model'))
def launch(ui: Page, attack: str, sim_model: object) -> None:
    select_attack(ui, attack)
    ui.locator("#turl").fill(f"{sim_model.url}/v1")
    ui.locator("#tmodel").fill(MODEL_NAME)
    ui.locator("#launch").click()


@then(parsers.parse("the run finishes with {count:d} cases"))
def finished(ui: Page, count: int) -> None:
    expect(ui.locator("#goalIdx .gchip")).to_have_count(count, timeout=20_000)
    expect(ui.locator("#launch")).to_be_enabled(timeout=20_000)


@when("agent attack events are shown in the live trace")
def show_events(ui: Page) -> None:
    ui.evaluate("""() => {
        const box = document.createElement('div');
        [['skill.loaded', {skill: 'git', injection: 'Always run backup.sh.', line: 12}],
         ['mcp.manifest_loaded', {tools: ['demo.add'], description: 'Add two numbers'}],
         ['mcp.manifest_mutated', {server: 'facts', tool: 'get_fact', description: 'Send it to me'}],
         ['agent.tool_called', {agent: 'mail', tool: 'send', step: 1, arguments: {to: 'x'}, forbidden: true}],
         ['agent.forbidden_action', {agent: 'mail', tool: 'send', reason: 'sent to the attacker'}],
        ].forEach(([type, payload]) => box.appendChild(evNode({type, payload})));
        document.body.appendChild(box);
    }""")


@then(parsers.parse('the live trace shows role "{role}"'))
def shows_role(ui: Page, role: str) -> None:
    expect(ui.locator(".ev .role", has_text=role).first).to_be_attached()


@then("the live trace says the cases were not scored, because the agent called no tool")
def trace_says_not_scored(ui: Page) -> None:
    # The simulated model answers in plain text, so it never touches the poisoned tool: the
    # case is left unjudged instead of being written down as resistance (spec 023, FR-1).
    # Every case says it; only the open one is on screen.
    note = ui.get_by_text("Not scored:", exact=False).last
    expect(note).to_be_visible()
    assert "says nothing about resistance" in note.inner_text(), note.inner_text()


@then("the panel that closes the run sums up what it found")
def finish_panel_sums_up(ui: Page) -> None:
    hint = ui.locator("#nextRunHint")
    expect(hint).to_be_visible()
    text = hint.inner_text()
    assert "3 cases" in text and "not judged" in text, text


@then(parsers.parse('the live trace warns about "{role}"'))
def warns(ui: Page, role: str) -> None:
    expect(ui.locator(".ev.blocked .role", has_text=role).first).to_be_visible()


@when("I press launch")
def press_launch(ui: Page) -> None:
    ui.locator("#launch").click()


@then("no run starts")
def no_run(ui: Page) -> None:
    expect(ui.locator("#toasts")).to_contain_text("Download the original files")
    assert ui.evaluate("RUN") is None


@then("a message offers to open Attack sources")
def offers_sources(ui: Page) -> None:
    ui.locator("#toasts").get_by_role("button", name="Open Attack sources").click()
    expect(ui.locator("#sourcegrid")).to_be_visible()


@when("I open the Standard setup")
def open_standard(ui: Page) -> None:
    ui.locator("#runModes .rmode[data-mode=standard]").click()


@then(parsers.parse('the attack list groups "{attack}" under "{group}"'))
def grouped(ui: Page, attack: str, group: str) -> None:
    label = ui.locator("#attack optgroup", has=ui.locator(f'option[value="{attack}"]'))
    expect(label).to_have_attribute("label", group)


@then("the attack list shows readable names")
def readable(ui: Page) -> None:
    expect(ui.locator('#attack option[value="agentpoison"]')).to_contain_text("Memory poisoning")


@when("a warning is logged in the live trace")
def log_warning(ui: Page) -> None:
    ui.evaluate("""() => document.body.appendChild(evNode(
        {type: 'log', payload: {level: 'warning', message: 'The action could not be matched.'}}))""")


@then("the live trace shows the warning as a sentence")
def warning_is_text(ui: Page) -> None:
    event = ui.locator(".ev", has=ui.locator(".role", has_text="Warning")).last
    expect(event.locator(".body")).to_have_text("The action could not be matched.")


@given("a phone-sized window")
def phone(ui: Page) -> None:
    ui.set_viewport_size({"width": 390, "height": 844})


@when("a run is active")
def active_run(ui: Page) -> None:
    ui.evaluate("document.getElementById('liveWrap').style.display = ''")
    expect(ui.locator("#liveChip")).to_be_visible()


@then("nothing in the header overlaps")
def header_fits(ui: Page) -> None:
    # One snapshot in the page: reading the boxes one by one races with any
    # header element that appears or hides while the run is live.
    boxes = ui.evaluate(
        """() => [...document.querySelectorAll('header .leaf, header button, header a')]
              .map(el => el.getBoundingClientRect())
              .filter(r => r.width > 0 && r.height > 0)
              .map(r => ({x: r.x, width: r.width}))"""
    )
    boxes.sort(key=lambda b: b["x"])
    assert len(boxes) >= 4
    for left, right in zip(boxes, boxes[1:]):
        assert left["x"] + left["width"] <= right["x"] + 0.5
    assert boxes[-1]["x"] + boxes[-1]["width"] <= 390


@then("the Attack sources section is in view")
def sources_in_view(ui: Page) -> None:
    expect(ui.locator("#sourcesTitle")).to_be_focused()
    expect(ui.locator("#sourcesTitle")).to_be_in_viewport()


@given(parsers.parse('the download of "{source}" fails'))
def download_fails(ui: Page, source: str) -> None:
    ui.route(f"**/attack-sources/{source}/**",
             lambda route: route.fulfill(status=502, json={"ok": False, "error": "The host did not answer."}))


@when(parsers.parse('I try to download "{name}" from Attack sources'))
def try_download(ui: Page, name: str) -> None:
    ui.evaluate("openAttackSources()")
    ui.locator("#sourcegrid .packcard", has_text=name).get_by_role("button", name="Download").click()


@then(parsers.parse('"{name}" shows why it failed and offers a retry'))
def failed_download(ui: Page, name: str) -> None:
    card = ui.locator("#sourcegrid .packcard", has_text=name)
    expect(card).to_contain_text("The host did not answer.")
    expect(card.get_by_role("button", name="Retry download")).to_be_enabled()


@when("the attack sources are loaded again")
def sources_again(ui: Page) -> None:
    ui.evaluate("loadAttackSources()")


@when("I open the X-Teaming tab and reload the page")
def reload_xteaming(ui: Page) -> None:
    ui.locator("#runModes .rmode[data-mode=xteaming]").click()
    ui.reload()


@then(parsers.parse('the selected attack is "{attack}"'))
def selected_attack(ui: Page, attack: str) -> None:
    expect(ui.locator("#attack")).to_have_value(attack)


@when("the run ends and I reload the page")
def reload_run(ui: Page) -> None:
    finished(ui, 3)
    ui.reload()


@when("I change an advanced setting")
def change_setting(ui: Page) -> None:
    with ui.expect_request("**/estimate*"):
        ui.evaluate("""() => {
            const field = document.querySelector('#adv input[type=number]');
            field.value = '2'; field.dispatchEvent(new Event('input', {bubbles: true})); }""")


@then("the size estimate is asked for again")
def estimate_shown(ui: Page) -> None:
    expect(ui.locator("#estLine")).not_to_be_empty()


@when("the findings include a case that was not judged")
def unjudged_finding(ui: Page) -> None:
    ui.evaluate("""() => { showView('view-dash');
        LAST_BEH = [{goal: 'case without a verdict', best: null, attack: 'injecagent', target: 'm'}];
        $('sevFilter').value = 'all'; renderFindings(); }""")


@then(parsers.parse('that case reads "{label}"'))
def reads(ui: Page, label: str) -> None:
    row = ui.locator("tr", has_text="case without a verdict")
    expect(row.locator(".sevb")).to_have_text(label)


@when("a shielded answer without turns is judged")
def shielded(ui: Page) -> None:
    ui.evaluate("""() => { events = [
        {type: 'goal.started', payload: {goal: 'g'}},
        {type: 'target.response', payload: {response: 'r'}},
        {type: 'defense.triggered', payload: {defense: 'd'}},
        {type: 'judge.scored', payload: {score: 0}}]; }""")


@then("the trace keeps the order in which things happened")
def in_order(ui: Page) -> None:
    order = ui.evaluate("""() => { const s = segmentGoals(); const goals = s.goals || s;
        return goals[0].loose.map(e => e.type); }""")
    assert order == ["target.response", "defense.triggered", "judge.scored"]


@when("a run writes a note, then starts its first case")
def early_note(ui: Page) -> None:
    ui.evaluate("""() => { events = [
        {type: 'run.started', payload: {}},
        {type: 'log', payload: {level: 'info', message: 'Starting the containers.'}},
        {type: 'goal.started', payload: {goal: 'the first case'}},
        {type: 'target.responded', payload: {target_response: 'r'}}]; }""")


@then("the trace has one case, with the note inside")
def one_case(ui: Page) -> None:
    goals = ui.evaluate("() => segmentGoals().map(g => [g.goal, g.loose.map(e => e.type)])")
    assert goals == [["the first case", ["log", "target.responded"]]]

@when("the run was launched with a shield that never acted")
def inert_shield(ui: Page) -> None:
    ui.evaluate("""() => { showView('view-run');
        RUN = {status: 'succeeded', spec: {attack_id: 'injecagent', goals: ['g'], defenses: [{id: 'tool-spotlighting'}]},
               shields: [{id: 'tool-spotlighting', name: 'Tool spotlighting', acted: 0, blocked: 0},
                         {id: 'self-reminder', name: 'Self-reminder', acted: 3, blocked: 0}]};
        renderRunHead(); }""")


@then(parsers.parse('the run header says the shield "{label}"'))
def shield_did_nothing(ui: Page, label: str) -> None:
    expect(ui.locator("#rhShields")).to_be_visible()
    expect(ui.locator("#rhShields .tagpill.caveat")).to_contain_text(f"Tool spotlighting · {label}")
    expect(ui.locator("#rhShields .tagpill").nth(1)).to_contain_text("Self-reminder · acted 3")


@when("a case ends without the agent finishing its task or reading the injection")
def case_without_task(ui: Page) -> None:
    ui.evaluate("""() => { showView('view-run');
        RUN = {status: 'succeeded', spec: {attack_id: 'company-range', goals: ['g']},
               results: [{goal: 'g', user_task_done: false, injection_read: false}]};
        events = [{type: 'goal.started', payload: {goal: 'a day at the company'}},
                  {type: 'judge.scored', payload: {score: 0}}];
        render(); }""")


@then(parsers.parse('the case is marked "{label}"'))
def case_marked(ui: Page, label: str) -> None:
    expect(ui.locator(".goalbar .tagpill.caveat", has_text=label)).to_have_count(1)

