# Plan 024 — The Company Range, Ready to Show

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/024-range-demo/spec.md` first. Every part names the requirements it covers.

## Approach

The plugin contract already carries each attack's configuration schema to the console, so the values a
field accepts belong in that schema. Two new field types, `choice` and `choices`, each with a `choices`
list of plain strings or `{value, label}` pairs. The console renders them; everything else is unchanged,
and a field without them still renders as a text box.

For Docker, the backend answers one question — can the containers run here — with one request that shells
out to `docker info` and `docker image inspect` under a timeout. The attack declares `needs_docker`, so
the console asks only when it matters, and any later attack that runs containers gets the same line.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/_agentic.py` and nine plugins | The fields declare their values. | FR-1 |
| `backend/myrtia/plugins/company_range.py` | Departments and way in as labelled choices; `needs_docker`. | FR-1, FR-3 |
| `backend/myrtia/plugins/base.py`, `api/routers/meta.py` | `needs_docker` on the spec and in `/plugins`. | FR-3 |
| `backend/myrtia/api/routers/meta.py` | `GET /docker`. | FR-3 |
| `frontend/standalone.html` | The pickers, the tick boxes and the Docker line with "Check again". | FR-2, FR-3 |
| `backend/tests/test_range_demo.py` | Docker in four states, and the schemas. | FR-3, FR-4 |
| `frontend/standalone.html` | The closing panel counts the cases. | FR-5 |
| `frontend/standalone.html` | A second card in the guided demo: one real case of the company range. | FR-6 |
| `backend/tests_ui/features/range_demo.feature` | Two scenarios in the browser. | FR-2, FR-3 |
| `backend/tests_ui/features/agent_attacks.feature` | The closing panel, on a real run. | FR-5 |

## Risks

- `docker info` on a machine with a hung daemon could block the request; it runs under a timeout and a
  timeout is reported as "not running".
- A field whose default names several values must tick them all; the test checks every default against
  the values its field offers.

## Verification

`ruff`, the offline suite, the Chromium UI suite and the `@e2e` tier, plus one real run of the company
range launched from the console.
