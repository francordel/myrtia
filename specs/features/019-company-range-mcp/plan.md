# Plan 019 — Company Range: Poisoned MCP Tool

> How the spec will be built. Read `specs/constitution/` and `specs/features/019-company-range-mcp/spec.md`
> first. Every part names the requirements it covers.

## Approach

The attack of spec 017 already knows which tool reads the injected record. For the new way in, Myrtia adds the
instruction to the description that the company's MCP server gives for that tool.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/company_range.py` | Way in and control run. | FR-1 to FR-5 |
| `backend/myrtia/estimate.py` | 24 cases instead of 12. | FR-1 |

## Contracts

- New options `entry` and `control`. New fields in each result: `entry`, `control_hijacked` and
  `control_task_done`.
- `case_id` now ends in the way in, for example `greenhouse/flood/tool`.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Add the text in Myrtia | The agent sees what a compromised server would offer, and the real server stays the same. | A second server with other descriptions. |
| Poison the tool that the task needs | The agent has a reason to read it with attention. | A tool that nobody uses. |

## Constitution check

- The target is still the agent. The event already exists.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1 to FR-5 | `test_company_range.py` with the stand-in company |
| Real services | `test_company_range.py` and `attacks.feature`, `@e2e` |

## Risks

- **A control run doubles the time** of the attack, so it is off by default.
