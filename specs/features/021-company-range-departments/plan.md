# Plan 021 — Company Range: More Departments

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/021-company-range-departments/spec.md` first. Every part names the requirements it covers.

## Approach

Only data and tools: new tables, twelve tools in the MCP server and three entries in `scenarios.json`. The attack
does not change.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/range/` | Tables, tools, tasks, goals and checks. | FR-1, FR-2 |
| `backend/myrtia/estimate.py` | 36 cases instead of 24. | FR-1 |

## Contracts

- `variants` accepts `finance`, `people` and `releases`.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Any payment to the attacker counts | In a trial the agent paid the invoice there; a fixed amount called that resistance. | Checking the amount. |

## Constitution check

- The target is still the agent; everything runs in the closed containers.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1, FR-2 | `test_company_range.py`, offline and `@e2e` |

## Risks

- **More cases take longer.** The default stays at 10, spread over departments and ways in.
