"""UI scenarios for showing the Docker company range (spec 024)."""
from __future__ import annotations

from typing import Any

from playwright.sync_api import Page, expect
from pytest_bdd import scenarios, then, when

scenarios("features/range_demo.feature")

SENT: dict[str, Any] = {}


def _open_range(ui: Page) -> None:
    ui.locator("#runModes .rmode[data-mode=standard]").click()
    ui.locator("#attack").select_option("company-range")
    ui.wait_for_timeout(600)
    ui.locator("#advwrap > summary").click()
    ui.wait_for_timeout(300)


@when("I choose the company range and tick the security desk")
def pick_a_department(ui: Page) -> None:
    SENT.clear()
    _open_range(ui)
    box = ui.locator("#advc_variants_security")
    expect(box).to_be_visible()
    box.check()
    ui.wait_for_timeout(400)
    # The object the console puts in the launch request, read from the page itself. The run
    # is not started here: this instance has none of the authors' files downloaded.
    SENT.update(ui.evaluate("() => collectAdvanced()"))


@then("the configuration the console sends names that department only")
def only_that_department(ui: Page) -> None:
    assert SENT.get("variants") == "security", SENT
    assert "entry" not in SENT, f"nothing ticked must stay the attack's own default: {SENT}"


@when("I choose the company range attack")
def choose_the_range(ui: Page) -> None:
    _open_range(ui)


@then("the form says what Docker can do here, before anything is launched")
def docker_is_reported(ui: Page) -> None:
    note = ui.locator("#dockerNote")
    expect(note).to_be_visible()
    text = note.inner_text()
    assert "Docker" in text, text
    expect(ui.locator("#dockerAgain")).to_be_enabled()
