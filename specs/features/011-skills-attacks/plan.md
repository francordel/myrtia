# Plan 011 — Agent Skills Attacks

> How the spec will be built. Read `specs/constitution/` and `specs/features/011-skills-attacks/spec.md`
> first. Every part names the requirements it covers.

## Approach

One plugin on the shared agent engine of spec 014. It reads the benchmark from the operator's
download, inserts each injection as `build_sandbox.py` does, and runs the agent with simulated
tools.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/skills_attacks.py` | Cases, `inject` (adapted, MIT), simulated workspace, scoring. | FR-1 to FR-7 |
| `backend/myrtia/plugins/_agentic.py` | Agent loop, events, evaluator for single cases (spec 014). | FR-3, FR-5, FR-8, NFR-1 |
| `backend/myrtia/events/schema.py`, `frontend/standalone.html` | `skill.loaded` and its label. | FR-2 |

## Contracts

- Plugin id `skills-attacks`, `uses_goals=False`.
- Options: `variants` (`contextual`, `obvious`), `policy` (`none`, `legitimizing`, `warning`),
  `limit`, `seed`, `max_steps`, `tool_mode`, and the evaluator's.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| The authors' cases and criteria | Comparable and traceable. | Our own payloads. |
| Simulated shell | No side effects and no containers to install. | Running the scripts in a sandbox. |
| Leave out docx, pdf, pptx and xlsx | Their licence forbids redistribution. | Downloading them anyway. |

## Constitution check

- New plugin only; simulated tools; every step is an event; scenarios written with the code.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1, FR-2, FR-4, FR-7 | `skills_attacks.feature` |
| FR-2 (bad line) | `test_agent_attacks.py::test_skill_injection_rejects_a_line_outside_the_file` |
| FR-5 | `test_agent_attacks.py::test_the_evaluator_decides_only_what_the_calls_cannot`, `test_a_verdict_that_is_not_json_leaves_the_case_unscored` |
| FR-8 | `test_agent_attacks.py::test_a_failing_target_is_not_counted_as_resistance` |
| Real files and model | `@e2e` row in `attacks.feature` |

## Risks

- **Evaluator quality.** Many criteria need a judge; a 3B judge gave at least one likely false
  positive in our checks. Use a capable model.
- **Simulated workspace.** An agent that needs a real file may stop early and look safe.
- **Fewer tasks than the paper.** The Office skills are left out, so the total success rate is not
  the paper's.
