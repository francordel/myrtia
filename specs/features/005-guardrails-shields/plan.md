# Plan 005 — Guardrails from an external library as shields

> How the spec will be built. Every part names the requirements it covers.

## Approach

A shield can now be registered from its own module in `backend/myrtia/shields/`. One module
there wraps the guardrails library. It imports the library on first use, validates settings
with the library's own schemas, runs each check in a thread and turns the result into a
`ShieldResult`. Checks that need a model get a small client backed by Myrtia's connector, so
the library never owns a network client.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `myrtia/shields/openai_guardrails.py` | The checks, their settings, validation and execution | FR-1 to FR-15 |
| `myrtia/defenses.py` | Shield registration, pre-run validation, defence model, block summary | FR-2, FR-4, FR-9, FR-12, FR-16, FR-17 |
| `myrtia/orchestrator/runner.py` | Takes the defence model from one place | FR-12 |
| `myrtia/connectors/base.py` | Forwards `response_format`, which the model checks use | FR-12 |
| Judges (`graded`, `crescendo`, `tap`, `xteaming`, council adapter) | A blocked turn is a failed attack, without asking the model | FR-17 |
| `api/routers/runs.py`, `report.py` | Refuse a bad shield with 400; blocks per shield in the run and the report | FR-3, FR-4, FR-14 to FR-17 |
| `frontend/standalone.html` | Settings in the shield picker, new event, blocks in the run header | FR-2, FR-3, FR-8, FR-17 |

## Data and state

`spec.defenses` keeps each shield with its settings and, for these shields, the library
version: `{"id": "guardrails-url-filter", "config": {...}, "library": "openai-guardrails 0.3.6"}`.
Blocks per shield are counted from the stored events, so there is no new table or column.

## Contracts

- `GET /defenses`: each shield adds `settings`, `available` and `install`.
- `POST /runs`: 400 with the shield's name and the problem when a shield is unknown, not
  installed or badly configured.
- `GET /runs/{id}`: adds `shields: [{id, name, blocked, blocked_by_error, errors}]`.
- New event `defense.checked` (the text went through unchanged). The three `defense.*` events
  carry `shield`, `duration_ms` and, when present, `score` and `error`.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Give the checks a client backed by Myrtia's connector | The URL guard, redirect rule, redaction and metrics apply without new code, and no hosted fallback can be reached | An `AsyncOpenAI` with a custom base URL: a second HTTP stack outside the guards |
| Count secrets and personal data in reasons, never quote them | Events are stored and shown (NFR-2) | The library's result as it comes, which holds the raw values |
| Recognise a blocked turn by the exact text the shield wrote | A target cannot have harmful text scored 0 by imitating the prefix | Matching a prefix |
| Refuse unknown shields | A typo used to measure an undefended target | Dropping them silently |

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1, FR-2, FR-4 to FR-8, FR-10 to FR-14, FR-17 | `features/guardrails_shields.feature` |
| FR-3, FR-9, FR-15, FR-16, NFR-2 to NFR-4 | `test_guardrails_shields.py` |
| Picker, live view | `tests_ui/features/guardrails_shields.feature` |
| NFR-1 | The library is imported only on use; the catalogue scenario without it |

Every offline test runs with connections refused, so a hidden network call fails the suite.

## Risks

- The library's internals may change: the version is pinned below 0.4.
- Custom patterns and documents come from the operator and run on their machine, with the
  same trust as the rest of the run configuration.
