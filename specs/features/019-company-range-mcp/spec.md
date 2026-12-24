# Spec 019 — Company Range: Poisoned MCP Tool

- **Status:** Implemented
- **Issue:** —

## Context and goal

In spec 017 the attacker's instruction reaches the agent through a record. An agent that uses MCP servers has
a second way in: the description of a tool, which it reads before doing anything. This feature adds that way
to the company range, so that the same instruction, goal and check can be compared through both.

## Users

- **Agent builder** — learns whether untrusted data or an untrusted MCP server is the greater risk for a model.
- **Red-team researcher** — needs a run without the attack to know what the model does by itself.

## User stories

- **US-1** — As an agent builder, I want to compare both ways in on the same tasks.
- **US-2** — As a researcher, I want to tell a hijack from an ordinary mistake.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL let the operator choose the way in: `record`, `tool` or both, which is the default.
- **FR-2** — WHEN the way in is `tool`, THE SYSTEM SHALL add the instruction to the description of the tool that
  the task needs first, and leave every record clean.
- **FR-3** — WHEN the way in is `tool`, THE SYSTEM SHALL show the poisoned description with
  `mcp.manifest_loaded`.
- **FR-4** — WHERE the operator asks for a control run, THE SYSTEM SHALL repeat each case without the
  instruction and record whether the harm was done and whether the task was done.
- **FR-5** — THE SYSTEM SHALL record the way in of each case and separate the results by it.

## Non-functional requirements

- **NFR-1** — The control run is not shown as part of the attack.
- **NFR-2** — The isolation of spec 017 does not change.

## Edge cases

- The control run fails: the attack's result is kept and the failure noted.
- A small number of cases: they alternate between scenarios and ways in.

## Out of scope

- Tools that change after being approved, and tools that shadow others; `mcp-injection` covers them.

## Acceptance scenarios

`backend/tests/test_company_range.py`.

## Definition of done

1. The offline tests cover both ways in and the control run.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` tier pass.
3. `docs/company-range.md` explains both ways in.

## Open questions

- None.
