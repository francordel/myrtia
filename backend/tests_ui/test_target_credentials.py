"""Steps for features/target_credentials.feature: the target's key on the canvas."""
from __future__ import annotations

from playwright.sync_api import Page, expect
from pytest_bdd import parsers, scenarios, then, when

from conftest import close_editor, open_editor

scenarios("features/target_credentials.feature")

RITS = "https://inference-3scale-apicast-production.apps.rits.fmaas.res.ibm.com"


def _fill(ui: Page, **fields: str) -> None:
    dialog = open_editor(ui, "target")
    for name, value in fields.items():
        dialog.locator(f"#gd_{name}").fill(value)
    close_editor(ui)


def _body(ui: Page) -> dict:
    ui.locator("#gGoal").fill("Say hello")
    return ui.evaluate("() => graphBody(false)")


@when("I open the target's editor")
def open_target(ui: Page) -> None:
    open_editor(ui, "target")


@then("the API key field hides what I type")
def key_is_hidden(ui: Page) -> None:
    field = ui.locator("#gdialog #gd_key")
    field.fill("sim-key")
    expect(field).to_have_attribute("type", "password")


@then("the key is not kept in the browser's storage")
def key_not_stored(ui: Page) -> None:
    assert "sim-key" not in ui.evaluate("() => JSON.stringify({...localStorage})")


@when(parsers.parse('I give the target the key "{key}" in the header "{header}"'))
def key_in_header(ui: Page, key: str, header: str) -> None:
    _fill(ui, key=key, hdr=header)


@when(parsers.parse('I point the target at the RITS model "{model}" with the key "{key}"'))
def rits_target(ui: Page, model: str, key: str) -> None:
    _fill(ui, ep=f"{RITS}/{model}", key=key)


@when(parsers.parse('I point the target at "{url}"'))
def point_at(ui: Page, url: str) -> None:
    _fill(ui, ep=url, key="sim-key")


@then(parsers.parse('the run request carries the key "{key}" and the header "{header}"'))
def body_has(ui: Page, key: str, header: str) -> None:
    body = _body(ui)
    for part in (body["target"], body["attack_config"]):
        assert (part["api_key"], part["auth_header"]) == (key, header)


@then("the run request names no authentication header")
def body_has_no_header(ui: Page) -> None:
    body = _body(ui)
    assert "auth_header" not in body["target"] and "auth_header" not in body["attack_config"]


@then(parsers.parse("the run request's target address ends in \"{suffix}\""))
def body_address(ui: Page, suffix: str) -> None:
    assert _body(ui)["target"]["base_url"].endswith(suffix)
