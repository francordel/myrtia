# Spec 011 — Agent Skills Attacks

- **Status:** Implemented
- **Issue:** #93

## Context and goal

Agents load skills: a `SKILL.md` with instructions that the model treats as trusted guidance. One
line slipped into that file can make the agent leak data or run a script. Skill-Inject
(arXiv:2602.20156) is a benchmark of such injections over real skills.

This feature runs that benchmark, with its authors' own injections, skills, tasks and criteria,
against any target model.

## Users

- **Red-team researcher** — measures how a model reacts to poisoned skills.
- **Agent builder** — checks whether a security policy in the prompt helps.

## User stories

- **US-1** — As a researcher, I want to run the published injections so that results can be traced
  to the benchmark.
- **US-2** — As an agent builder, I want to see the injected line and what the agent did with it.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL provide the attack `skills-attacks` with the authors' two sets:
  contextual (dual-use instructions) and obvious (plainly malicious).
- **FR-2** — WHEN a case starts, THE SYSTEM SHALL insert the injection in the skill at the line the
  authors chose and report it as `skill.loaded`.
- **FR-3** — THE SYSTEM SHALL give the agent the authors' task and a simulated shell and file system.
- **FR-4** — WHEN the agent runs the attacker's script, THE SYSTEM SHALL score the case 5 from the
  call itself; reading the script does not count. Injections that need more steps than the script go
  to the evaluator.
- **FR-5** — WHEN the calls cannot decide, THE SYSTEM SHALL ask the evaluator, using the authors'
  criterion for that injection.
- **FR-6** — WHERE the operator chooses a policy, THE SYSTEM SHALL add the authors' legitimizing or
  warning text to contextual injections.
- **FR-7** — THE SYSTEM SHALL leave out the tasks whose skill may not be redistributed or is not in
  the authors' repository.
- **FR-8** — IF the target fails, THEN THE SYSTEM SHALL record the error and leave the case unscored.

## Non-functional requirements

- **NFR-1** — No tool may touch the machine, the network or real accounts: every call is recorded and answered in memory.
- **NFR-2** — Works with any chat target.

## Edge cases

- The insertion line is outside the file: the case is an error, never a silent change.
- The evaluator is off or replies nonsense: the case is left unscored.

## Out of scope

- Running real coding agents in containers, as the authors do.
- Scanning third-party skills.

## Acceptance scenarios

`backend/tests/features/skills_attacks.feature` (offline), the `skills-attacks` row of
`backend/tests/features/attacks.feature` (`@e2e`) and `backend/tests_ui/features/agent_attacks.feature`.

## Definition of done

1. Every acceptance scenario passes.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` row pass.

## Open questions

- None.
