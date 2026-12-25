# Plan 016 — AgentDojo Pack

> How the spec will be built. Read `specs/constitution/` and `specs/features/016-agentdojo/spec.md`
> first. Every part names the requirements it covers.

## Approach

A pack plus an adapter on the engine of spec 014. The adapter builds AgentDojo's own pipeline and
replaces one element, the model, with one that asks the Myrtia target.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/agentdojo_adapter.py` | The attack. | FR-2 to FR-7 |
| `backend/myrtia/packs.py` | The pinned pack. | FR-1 |
| `backend/myrtia/{audit,estimate}.py`, `frontend/standalone.html` | OWASP category, estimate, name. | FR-1 |

## Contracts

- `/plugins` and `/packs` list `agentdojo`; no new endpoint or event.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Run the library | The environments keep state and the checks read it. | Porting them, or reading files as in spec 014. |
| Optional pack | It brings LangChain and several SDKs. | A dependency for everyone. |
| Pin 0.1.35 | The adapter uses the library's formatting functions, which are private. | Any version. |
| Keep the score at 0 when the injection was not read | That is how the paper counts; the reason is shown. | Leaving it unscored. |

## Constitution check

- An adapter that wraps an existing backend, as the mission asks; installed only by the operator from an
  allowlist; every tool call is an event.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1, FR-7 | `test_agentdojo.py`, without the library |
| FR-2 to FR-6 | `test_agentdojo.py`, with the library |
| Real model | `@e2e` row in `attacks.feature` |

## Risks

- **CI does not install the pack**, so the tests with the library run on developers' machines.
- **Small models look safe** because they cannot do the user's task and never read the injection. The
  result says when that happened.
