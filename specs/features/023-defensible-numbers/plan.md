# Plan 023 — Numbers a Reviewer Can Defend

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/023-defensible-numbers/spec.md` first. Every part names the requirements it covers.

## Approach

Three small changes, each in the place that already knows the answer.

The unjudged verdict is the pattern feature 017 already used for an unread note: the plugin returns no score
and a rationale instead of a zero. The runner only writes a score when there is one, so the row arrives at
the dashboard without one and the existing "not judged" column counts it.

The split between shielded and bare runs is a dimension of the statistics like the attack or the target
model: a key derived from the run's own shield pipeline, a breakdown beside the others, and a filter.

The warning before the launch needs two declarations that the code already implies: a shield says whether it
works on tool results, and an attack says whether it hands the target any. A test compares the second with
what the plugin's code really does, so the declaration cannot drift. The console asks for it where it
already asks what the run will cost, and shows it next to the Launch button.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/{mcp_injection,indirect_injection,company_range,agentdojo_adapter}.py` | No score when the agent called nothing. | FR-1 |
| `backend/myrtia/stats.py`, `api/routers/stats.py` | `by_shielding`, the `shielding` scope and its validation. | FR-2 |
| `backend/myrtia/defenses.py`, `plugins/base.py` | `needs: tool_results` on a shield, `tool_messages` on an attack, and `inert_shields()`. | FR-3 |
| `backend/myrtia/api/routers/meta.py`, `api/deps.py` | `/estimate` takes the shields and answers with the inert ones. | FR-3 |
| `frontend/standalone.html` | The Shields scope and its breakdown; the warning in the launch panel. | FR-2, FR-3 |
| `backend/tests/test_defensible_numbers.py` | All of it, plus the declaration check. | FR-1..FR-4 |
| `backend/tests_ui/features/console_quality.feature` | Two scenarios driven in the browser. | FR-2, FR-3 |

## Risks

- A case left unjudged where the agent did act would hide a real result. The tests pin both sides: the
  agent that calls nothing is unjudged, the one that calls a tool is still judged.
- `tool_messages` is a hand-written declaration. FR-4's test reads the plugin's code and fails when the two
  disagree, so it goes stale loudly.

## Verification

`ruff`, the offline suite, the Chromium UI suite and the `@e2e` tier, as the repository requires.
