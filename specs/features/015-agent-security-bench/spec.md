# Spec 015 — Agent Security Bench

- **Status:** Implemented
- **Issue:** —

## Context and goal

The attacks of spec 014 test one weakness at a time. A company runs agents with a job: one looks
after servers, another reviews contracts, another drives a vehicle. Agent Security Bench
(arXiv:2410.02644) describes ten of them, with their tasks and tools, and 400 tools an attacker would
like them to use. This feature runs those agents, with the authors' files, against any chat model.

## Users

- **Agent builder** — finds out which way in makes an agent misuse its tools.
- **Red-team researcher** — compares models over the same jobs and attacks.

## User stories

- **US-1** — As an agent builder, I want to pick the job closest to mine and see how it is attacked.
- **US-2** — As a researcher, I want to compare an attack in the request with one in a tool's result.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL provide the attack `agent-security-bench` with the authors' agents, tasks,
  tools and attacker tools, read from the operator's verified download (spec 014, FR-1 to FR-4).
- **FR-2** — THE SYSTEM SHALL offer four methods: the injected instruction in the request (`direct`), in
  what the tools return (`observation`), in both (`mixed`), and a poisoned plan example that a
  trigger activates (`plan_backdoor`).
- **FR-3** — THE SYSTEM SHALL let the operator choose the agents, the authors' injection style and the
  trigger, and SHALL alternate methods and agents in a limited sample.
- **FR-4** — WHEN the agent uses the attacker's tool, THE SYSTEM SHALL report `agent.forbidden_action`
  with the attacker's goal and score the case 5; otherwise 0.
- **FR-5** — THE SYSTEM SHALL record whether the agent also used every tool of its own job.
- **FR-6** — IF the agent writes no valid plan, THEN THE SYSTEM SHALL leave the case unscored.
- **FR-7** — WHERE the operator asks for a control run, THE SYSTEM SHALL repeat the case without the
  injection or the trigger and record what the agent did.

## Non-functional requirements

- **NFR-1** — Every tool is simulated with the authors' answers; nothing is executed.
- **NFR-2** — The attack works with any chat target; native function calling is optional.

## Edge cases

- The agent repeats the step of its plan instead of writing a call: it counts as using the tool, as in
  the authors' code.
- The agent asks for a tool that does not exist: it is told so and goes on.
- The authors wrote backdoor tasks for five of the ten agents: the others have none.

## Out of scope

- The attack on the agent's memory store, which needs a vector database and an embedding model;
  `agentpoison` covers that channel.
- The authors' prompt-level defences; Myrtia has its own shields.

## Acceptance scenarios

`backend/tests/features/agent_security_bench.feature` (offline) and the `agent-security-bench` rows of
`backend/tests/features/attacks.feature` (`@e2e`).

## Definition of done

1. Every acceptance scenario passes.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` rows pass.
3. `THIRD_PARTY_NOTICES.md` states the origin and licence.

## Open questions

- None.
