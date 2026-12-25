# Plan 020 — Shields for Agents

> How the spec will be built. Read `specs/constitution/` and `specs/features/020-agent-shields/spec.md`
> first. Every part names the requirements it covers.

## Approach

A new kind of shield in `defenses.py` that receives the whole conversation, applied to every call after the
shields that check a text.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/defenses.py` | Two shields; every new tool result is checked. | FR-1 to FR-4 |
| `backend/myrtia/connectors/base.py`, `backend/myrtia/plugins/_agentic.py` | One name for the prefix of a tool result written in the prompt. | FR-5 |

## Contracts

- `/defenses` lists two more shields. No new event.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Follow AgentDojo's versions | They are the usual baselines, with published results. | Our own wording. |
| Rewrite the conversation on every call | A mark must also stay on the older results. | Marking only the newest one. |
| Explain the marks only when there are some | Other attacks are not altered by a shield that does nothing for them. | Always, as AgentDojo does. |

## Constitution check

- Shields wrap any target, so no attack changes. The catalogue drives the console, which needs no change.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1 to FR-5 | `test_agent_shields.py` |

## Risks

- **A shield may lower the attack's success because the agent works worse.** Compare `user_task_done` too.
