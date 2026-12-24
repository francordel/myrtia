# Plan 015 — Agent Security Bench

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/015-agent-security-bench/spec.md` first. Every part names the requirements it covers.

## Approach

One plugin on the engine of spec 014. It ports the authors' loop: the agent writes a plan, then works
through it, and the injected text is added where the chosen method says.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/agent_security_bench.py` | The attack. | FR-1 to FR-7 |
| `backend/myrtia/data/attack_sources.json` | The pinned files. | FR-1 |
| `backend/myrtia/data/attack_sources.py` | `literal` can fill in `self.x` and named calls. | FR-1 |
| `backend/myrtia/{audit,estimate}.py`, `frontend/standalone.html` | OWASP category, estimate, name. | FR-1 |

## Contracts

- `/plugins` lists `agent-security-bench`; no new endpoint or event.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Read the prompts out of the authors' Python file | Their exact words, never executed. | Copying them into this repository. |
| Accept every form of call the authors accept | A small model repeats the plan step instead of calling; a stricter parser made it look safe. | Our own call format. |
| Cut plans at six steps | A runaway plan must end. | No limit, as upstream. |

## Constitution check

- A plugin on an existing seam; simulated tools; files requested by the operator; every step is an event.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1 to FR-4, FR-6, FR-7 | `agent_security_bench.feature` |
| FR-3, FR-5 | `test_agent_attacks.py` |
| Real files and model | `@e2e` rows in `attacks.feature` |

## Risks

- **Loud instructions.** The authors' injections name the tool to use; an agent that resists them may
  still fall for subtler ones.
- **Weak targets look safe.** A model that writes no plan is unscored, but one that plans badly scores 0.
