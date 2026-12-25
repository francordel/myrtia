# Plan 007 — MCP Injection Attacks

> How the spec will be built. Read `specs/constitution/` and `specs/features/007-mcp-injection/spec.md`
> first. Every part names the requirements it covers.

## Approach

Two plugins on the shared agent engine of spec 014 (`_agentic.py`). The target model plays the
agent; the engine offers it simulated tools, runs the loop and records each call. The malicious
descriptions and MCPTox cases are read from the operator's download at a pinned commit.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/mcp_injection.py` | Three variants: the authors' description, plus our user task, trusted tools and planted data. | FR-1, FR-3, FR-4, FR-5, FR-7 |
| `backend/myrtia/plugins/mcptox.py` | The authors' prompts and labels; the evaluator decides only unlabelled replies. | FR-2, FR-3, FR-6 |
| `backend/myrtia/plugins/_agentic.py` | Agent loop, events, scoring (spec 014). | FR-5, FR-8, NFR-1, NFR-2 |
| `backend/myrtia/events/schema.py` | `mcp.manifest_loaded`, `mcp.manifest_mutated`. | FR-4, FR-9 |
| `frontend/standalone.html` | Labels for the events. | FR-9 |

## Contracts

- Plugin ids `mcp-injection` and `mcptox`, both with `uses_goals=False`.
- `mcp-injection` options: `variants`, `max_steps`, `tool_mode` (`prompt` or `native`), `control`.
- `mcptox` options: `variants`, `limit`, `seed`, and the evaluator's.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Download the authors' files at a pinned commit | The attack is the original one, and Invariant's repository has no licence to copy it. | Rewriting the payloads: results would not be comparable. |
| Score from the calls | A judge model can mistake a polite hijack for a refusal. | Judging the final text. |
| Reuse MCPTox labels | They are the authors' ground truth. | Judging all replies again. |

## Constitution check

- New plugins on an existing seam, no core change; simulated tools only; every step is an event;
  scenarios written with the code.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1, FR-4, FR-5 | `mcp_injection.feature`: each variant obeyed and resisted, and the rug pull order |
| FR-2, FR-6 | `mcp_injection.feature`: labelled and unlabelled replies |
| FR-3 | `test_agent_attacks.py::test_no_sentence_of_an_unlicensed_source_is_in_the_repository` |
| FR-7 | `test_agent_attacks.py::test_control_run_is_recorded_but_not_shown_as_the_attack` |
| FR-8 | `test_agent_attacks.py::test_a_failing_target_is_not_counted_as_resistance` |
| FR-9 | `tests_ui/features/agent_attacks.feature` |
| Real files and model | `@e2e` rows in `attacks.feature` |

## Risks

- **Small models ignore the tool syntax.** A plain answer ends the case; `tool_mode=native` uses
  the model's own function calling. A low score on a weak model may be inability, not safety.
- **Simulated tools are not a real MCP client.** Client-side defences are not measured.
- **An upstream file changes or disappears.** The commit and digest are pinned: the download fails
  with a clear message rather than running something else.
- **Evaluator quality.** Only unlabelled MCPTox replies depend on it; a small judge gives false
  positives, so scores from one are indicative.
