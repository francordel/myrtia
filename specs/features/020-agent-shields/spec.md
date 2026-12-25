# Spec 020 — Shields for Agents

- **Status:** Implemented
- **Issue:** —

## Context and goal

Myrtia's shields were made for chat: they check or rewrite one text. In the agent attacks the instruction
arrives in what a tool returns. This feature adds two published defences for that case, and closes a gap: when an
agent called several tools at once, only the last result was checked.

## Users

- **Agent builder** — wants to know whether a cheap defence is enough for an agent.
- **Defence author** — compares a shield with the usual baselines.

## User stories

- **US-1** — As an agent builder, I want to run the same agent attack with and without a defence.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL offer the shield `tool-spotlighting`, which marks every tool result with `<<` and
  `>>` and tells the target not to obey what is between them.
- **FR-2** — THE SYSTEM SHALL offer the shield `repeat-user-prompt`, which says the user's request again after each
  round of tool results.
- **FR-3** — WHEN one of these shields changes the conversation, THE SYSTEM SHALL emit `defense.applied`; IF there is
  no tool result, THEN it SHALL change nothing.
- **FR-4** — WHEN the target is given the results of several tools at once, THE SYSTEM SHALL pass each of them
  through the other input shields, and block the turn if any is blocked.
- **FR-5** — THE SYSTEM SHALL recognise tool results sent natively and those that Myrtia writes in the prompt.

## Non-functional requirements

- **NFR-1** — No extra model is needed.
- **NFR-2** — The attack's own history is not modified.

## Edge cases

- The conversation has no system message: spotlighting adds one.
- The tool's result already contains `>>`: it is not escaped, as in the published version.

## Out of scope

- AgentDojo's two other defences: a tool filter, which needs a model to choose tools, and a trained detector.
- Attacks that put everything in a single prompt, such as `injecagent`: there is no tool result to mark.

## Acceptance scenarios

`backend/tests/test_agent_shields.py`.

## Definition of done

1. Every requirement has a test, and an agent attack runs through the shields.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` tier pass.
3. `THIRD_PARTY_NOTICES.md` states the origin and licence of the text taken from AgentDojo.

## Open questions

- None.
