"""The application with stand-in files for `mcp-injection`, so that a scenario can launch it.

The authors' files have no licence and are never committed; the texts used here are ours.
Every other source stays not downloaded.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

from attack_fixtures import FILES  # noqa: E402

from myrtia.api.app import app  # noqa: E402, F401 - served by uvicorn
from myrtia.data import attack_sources  # noqa: E402

_SOURCE = "invariant-mcp"
_installed, _verified = attack_sources.installed, attack_sources._verified
attack_sources.installed = lambda source: source == _SOURCE or _installed(source)
attack_sources._verified = lambda source, name: (
    FILES[source][name].encode() if source == _SOURCE else _verified(source, name))
