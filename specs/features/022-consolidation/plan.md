# Plan 022 — Consolidation: Nothing Half-Wired

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/022-consolidation/spec.md` first. Every part names the requirements it covers.

## Approach

Three small fixes and one new test file. The console already loads the shields and the packs to draw them, so
the assistant's prompt is built from those arrays instead of a literal. The audit keeps its map but stops
defaulting. The range's database gets a statement timeout, so a slow query comes back as an error.

The test file is the point of the feature: it reads the console and the maps and compares them with the
registry, so the next attack cannot be half-wired.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `frontend/standalone.html` | The assistant's prompt lists the shields and packs it loaded, and names the downloads. | FR-1, FR-2 |
| `backend/myrtia/audit.py` | An unmapped attack is reported apart. | FR-3 |
| `backend/myrtia/range/server.py` | `statement_timeout` on the company's connections. | FR-5 |
| `backend/tests/test_consolidation.py` | The wiring of every attack, shield and pack. | FR-4 |
| `backend/myrtia/defenses.py`, `api/routers/runs.py` | What each shield did, and the settings that chose the cases. | FR-8, FR-9 |
| `backend/myrtia/audit.py`, `report.py` | No success rate where nothing was judged; a judged column. | FR-11 |
| `backend/myrtia/orchestrator/runner.py` | A run whose every case failed is a failed run. | FR-12 |
| `backend/tests/conftest.py` | The suite writes to a temporary store. | FR-16 |
| `backend/myrtia/range/compose.yaml` | The database drops its capabilities too. | FR-17 |
| `frontend/standalone.html` | A way out of an empty scope; the assistant in the header; reduced motion; names on every control; the tab strips on the arrow keys. | FR-18..FR-22 |
| `backend/myrtia/api/routers/runs.py` | An unknown export format is refused; own-cases attacks need no goal. | FR-23, FR-24 |
| `backend/myrtia/estimate.py` | What an attack prepares before its first call. | FR-6 |
| `frontend/standalone.html` | The canvas gives the keyboard's focus back after a redraw. | FR-7 |

## Contracts

- `/defenses` and `/packs` are unchanged; the console reads what it already read.
- The audit gains the category `unmapped`, named "Not mapped (review)".

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| The map must cover every attack, checked by a test | A silent default put toolkits under prompt injection in a compliance report. | Leaving the default and mapping by hand. |
| 20 s statement timeout | Longer than any honest query of this database, shorter than the minute the client waits. | Letting the client's timeout handle it, which lost the case. |
| The test reads the console as text | It has no build step and no module system to import. | Exporting the lists from the backend. |

## Constitution check

- No behaviour of an attack changes; the target is still a model or an agent.
- English only, no build step, the console stays one file.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1, FR-2 | `tests_ui/features/assistant.feature`, in the browser |
| FR-3 | `tests/test_consolidation.py::test_an_unmapped_attack_is_reported_apart` |
| FR-4 | `tests/test_consolidation.py`, the whole file |
| FR-5 | `tests/test_company_range.py`, offline and `@e2e` |
| FR-6 | `tests/test_api.py::test_the_estimate_counts_what_an_attack_prepares` |
| FR-7 | `tests_ui/features/agent_cards.feature`, in the browser |
| FR-8, FR-10 | `tests_ui/features/agent_attacks.feature`, in the browser |
| FR-9 | `tests/test_api.py` |
| FR-11 | `tests/test_audit.py` |
| FR-12 | `tests/test_agent_robustness.py` |
| FR-13, FR-14, FR-15 | `tests_ui/features/builder.feature`, in the browser |
| FR-16 | `tests/test_consolidation.py` |
| FR-17 | `tests/test_company_range.py` |
| FR-18..FR-22 | `tests_ui/features/console_quality.feature`, in the browser |
| FR-23, FR-24 | `tests/test_api.py` |
| FR-25 | `tests_ui/features/agent_cards.feature`, `tests_ui/features/agent_attacks.feature` |
| FR-26 | `tests_ui/features/console_quality.feature`, in the browser |
| FR-27 | `tests/test_api.py` |

## Risks

- **A test that reads the console by regular expression breaks when the file is reformatted.** It matches the
  two arrays by name and fails with a message that says what to change, so the fix is obvious.
- **A statement timeout could cut an honest query.** 20 s against a database of a few dozen rows in tmpfs.
