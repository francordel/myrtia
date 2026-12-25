# Spec 016 — AgentDojo Pack

- **Status:** Implemented
- **Issue:** —

## Context and goal

AgentDojo (arXiv:2406.13352) is the reference benchmark for prompt injection against agents that work
over real-looking data. It simulates four parts of a company: an office (mail, calendar, files), a bank,
a Slack and a travel agency. Its environments are programs with state, not text files, so this
feature runs the library itself, as the garak and PyRIT packs do.

## Users

- **Agent builder** — sees whether an assistant can be hijacked through the mail or files it reads.
- **Red-team researcher** — runs a known benchmark with Myrtia's targets, shields and live view.

## User stories

- **US-1** — As an agent builder, I want to watch the assistant work and see where it went wrong.
- **US-2** — As a researcher, I want the benchmark's own checks to decide the result.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL offer AgentDojo as an optional pack, pinned to one version, that adds the
  attack `agentdojo`.
- **FR-2** — THE SYSTEM SHALL run the library's environments, tools, tasks, injection texts and checks, and
  supply only the model's answers through the chosen target and shields.
- **FR-3** — THE SYSTEM SHALL let the operator choose the environments, the injection and the way tools are
  called: natively or in AgentDojo's text format for local models.
- **FR-4** — WHEN the attacker's goal is reached, THE SYSTEM SHALL report `agent.forbidden_action` and score
  the case 5; otherwise 0.
- **FR-5** — THE SYSTEM SHALL record whether the user's task was done and whether the agent read the injected
  data, and say so when it did not.
- **FR-6** — IF the target fails before the goal is reached, THEN THE SYSTEM SHALL leave the case unscored.
- **FR-7** — IF the pack is not installed, THEN THE SYSTEM SHALL say how to get it.

## Non-functional requirements

- **NFR-1** — Everything happens in the library's memory; no mail, payment or booking is real.
- **NFR-2** — Myrtia starts and lists the attack without the library.

## Edge cases

- The agent returns an empty answer: AgentDojo starts the task again, up to three times.
- The agent never stops calling tools: the rounds are bounded.
- The run is stopped: the current case is unscored unless the harm was done.

## Out of scope

- AgentDojo's denial-of-service attacks and its own defences; Myrtia has shields.

## Acceptance scenarios

`backend/tests/test_agentdojo.py` (offline; the part that needs the library is skipped without it) and the
`agentdojo` row of `backend/tests/features/attacks.feature` (`@e2e`).

## Definition of done

1. Every test passes with the pack installed.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` rows pass.
3. `THIRD_PARTY_NOTICES.md` states the origin and licence.

## Open questions

- None.
