"""Scenarios that fail on purpose.

Not collected by default (the file name does not match `test_*.py`). The harness
scenarios run this file in a separate pytest process and inspect what it leaves behind.
"""
from __future__ import annotations


def _reach_outside(page) -> None:
    """Ask the page for something off this machine, so the harness has a block to record.

    Until the console's fonts were inlined (issue #44) every page load fetched Google
    Fonts and gave the harness that line by accident. The console now asks for nothing
    outside, so a scenario that means to test the record of blocked requests has to make
    one itself.
    """
    # A navigation, not a fetch: the console's own Content-Security-Policy stops an
    # external image or request before the harness's router ever sees it, and only a
    # request the router turns away is recorded as blocked.
    other = page.context.new_page()
    try:
        other.goto("https://example.invalid/", timeout=5000)
    except Exception:  # noqa: BLE001 — being turned away is the point
        pass
    other.close()


def test_fails_on_assertion(console_page) -> None:
    _reach_outside(console_page)
    assert console_page.locator(".this-element-does-not-exist").count() == 1


def test_raises_script_error(console_page) -> None:
    _reach_outside(console_page)
    console_page.evaluate("setTimeout(() => { throw new Error('boom-script') }, 0)")
    console_page.wait_for_timeout(300)
