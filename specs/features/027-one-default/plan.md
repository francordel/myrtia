# Plan 027 — One Default per Setting

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/027-one-default/spec.md` first. Every part names the requirements it covers.

## Approach

`AgenticAttack.option` gains a step: when the key is absent or empty, look the attack up in the
registry by its factory and return the default its schema declares; only when no schema declares the
key does the default named at the call stand. A sentinel tells an undeclared key apart from a
declared default of `None`.

The lookup is by factory identity, so an attack registered under two ids resolves to whichever spec
holds its factory — both carry the same schema. The registry import is local to the method, so the
plugin module keeps importing nothing from the registry at module scope.

With one default per setting, the company range can simply declare the one that makes it worth
watching, and the demo command can stop repeating it.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/_agentic.py` | `declared_default` + `option` consults it. | FR-1, FR-2 |
| `backend/myrtia/plugins/company_range.py` | `tool_mode` declared `native`, with the reason. | FR-3 |
| `backend/myrtia/demo.py` | `--tool-mode` and `--steps` default to the attack's own. | FR-4 |
| `backend/tests/test_one_default.py` | Every agentic attack, every declared setting. | FR-1 … FR-3 |
| `docs/demo.md` | Says the range defaults to the API, not the demo. | FR-3 |

## Risks

- An attack whose factory is a wrapper, not the registered class, would not resolve; the test walks
  every registered agentic attack and would fail on it.
- A target with no function calling now needs `tool_mode: prompt` for the range; the error already
  says exactly that, and the form still offers it.

## Verification

- `ruff`, the offline suite, the UI suite.
- The company range launched from the demo command with nothing set, against the real containers.
