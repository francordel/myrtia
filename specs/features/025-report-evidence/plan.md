# Plan 025 — A Report That Shows the Evidence

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/025-report-evidence/spec.md` first. Every part names the requirements it covers.

## Approach

`render_report` already receives the run's redacted dictionary, and the rows of an agent attack already
carry `tool_calls`, `forbidden_actions_triggered`, `rationale`, `user_task_done` and `injection_read`. One
helper turns those into a block under the target's response; the rest of the report is unchanged, and a
row without them renders exactly as before.

Everything printed comes from a model or a tool, so every piece goes through the same escaping the rest of
the report uses, and the two lengths are capped.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/report.py` | `_evidence()` and its styles under each case. | FR-1..FR-5 |
| `backend/tests/test_report_evidence.py` | The first tests of the printable report. | FR-1..FR-5 |

## Risks

- A long run could make a heavy document: the call list is capped at forty per case and says how many were
  left out.
- The report is handed to other people, so nothing a model wrote may become markup: a test renders a tool
  named `<script>` and a rationale with an `onerror` attribute.

## Verification

`ruff`, the offline suite, the UI suite, and the report of a real company-range run read end to end.
