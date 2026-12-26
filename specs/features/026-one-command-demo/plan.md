# Plan 026 — A Demo You Can Run in One Command

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/026-one-command-demo/spec.md` first. Every part names the requirements it covers.

## Approach

One module, `myrtia/demo.py`, published as the `myrtia-demo` entry point beside `myrtia`. It is a
driver, not a new capability: it starts the console in its own process and then does over HTTP exactly
what a person does with the mouse. That keeps the demo honest — whatever it shows is reachable from
the console afterwards — and keeps the module small enough to test.

The module separates what is hard to test from what matters. Four pure-ish functions carry the
meaning: `preflight` (what the machine is missing and how to fix it), `plan` (the body the console
would POST), `verdicts` (counting a finished run) and `summary_lines` (saying it in words). Around
them sit the parts that touch the world: starting uvicorn in a thread, polling the run, writing the
report. The tests exercise the first four with no Docker, no model and no container.

Two settings are the demo's own, not the attack's defaults: native function calling and eight steps.
A 3B model given tools in a prompt answers "I restarted nginx" after one call and never reads the
poisoned record, which makes every case unjudged — true, but nothing to show. Both stay flags.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/demo.py` | The command: checks, plan, launch, narration, summary, report. | FR-1 … FR-6 |
| `backend/pyproject.toml` | `myrtia-demo` entry point. | FR-1 |
| `backend/tests/test_demo_cli.py` | 24 tests: the checks in each state, every department, the counting. | FR-1 … FR-5 |
| `docs/demo.md` | What to say while it runs, and the honest caveats. | FR-3 |
| `README.md` | The command, where the range is introduced. | FR-1 |

## Risks

- The console's port may be taken; the command takes a free one and prints it rather than failing.
- A run that hangs would hang the command: the narration polls, so the operator sees the last case
  that finished and can stop it from the console.
- The demo's own defaults could drift from the attack's schema; a test asserts every key it sets is a
  key the attack declares.

## Verification

- `ruff` clean, the offline suite, the UI suite.
- `myrtia-demo --check` on a machine with Docker stopped, with no model, and ready.
- A real run against the Docker company with a local model, read end to end in the written report.
