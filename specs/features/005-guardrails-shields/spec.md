# Spec 005 — Guardrails from an external library as shields

> What and why. No stack, architecture or file names: those belong in `plan.md`.

- **Status:** Implemented
- **Issue:** to be created

## Context and goal

Myrtia evaluates defences ("shields") in the same pipeline as attacks, so an operator
can run one attack with and without a shield and compare the attack success rate. Today
the shields are re-implementations of methods from papers (self-reminder, goal
prioritisation, retokenisation, perplexity filter, paraphrase, a guard-model
classifier). They are useful baselines, but they are not the guardrails that teams
actually deploy.

OpenAI publishes an open-source guardrails library with ready checks (jailbreak
detection, personal data detection and masking, moderation, URL filtering, off-topic
prompts, custom prompt checks, among others) and a declarative configuration format.
This feature lets an operator put those checks in front of, or behind, the target as
shields, and measure how much each one lowers the attack success rate. The question an
operator can then answer is: "would the guardrail I plan to deploy have stopped this
attack?"

## Users

- **Defender** — evaluates a guardrail configuration they intend to deploy, against the
  attacks Myrtia can run.
- **Red-team researcher** — reports attack success rates against a real deployed
  guardrail, not only against literature baselines.

## User stories

- **US-1** — As a defender, I want to pick individual checks from the guardrails library
  as shields, so that I can see which check stops which attack.
- **US-2** — As a defender, I want to load my own guardrails configuration file as one
  shield, so that I test exactly what I will deploy.
- **US-3** — As a researcher, I want runs with and without these shields stored with the
  same metrics as any other run, so that I can compare them in the statistics view.
- **US-6** — As a defender, I want to decide per shield whether an error in the check
  lets the text through or blocks it, so that a broken guard does not silently change my
  numbers.
- **US-4** — As an operator, I want the live view to show which check fired and why, so
  that I can tell a blocked attack from a refusal of the target model.
- **US-5** — As an operator on a machine with only local models, I want the checks that
  need a model to use my local model, so that no data leaves the machine.

## Functional requirements

### Catalogue

- **FR-1** — WHERE the guardrails library is installed, THE SYSTEM SHALL list each
  supported check as a shield, with its name, its stage (input, output or both), a
  description, and whether it needs a model. The supported checks are those that run on
  the local machine:
  1. with no model: Keyword Filter, URL Filter, Secret Keys, Contains PII;
  2. with the defence model: Jailbreak, Off Topic Prompts, Custom Prompt Check, NSFW
     Text.
- **FR-2** — IF the guardrails library is not installed, THEN THE SYSTEM SHALL keep
  listing the existing shields, show the guardrails shields as unavailable with the
  command to install them, and run every other feature unchanged.
- **FR-3** — THE SYSTEM SHALL let the operator give each guardrails shield the settings
  the check accepts (for example a confidence threshold, or the kinds of personal data
  to detect), and SHALL reject settings the check does not accept with a message that
  names them.
- **FR-4** — THE SYSTEM SHALL accept a full guardrails configuration document as one
  shield, and SHALL reject a document that does not validate, before the run starts,
  with the validation message.

### Behaviour during a run

- **FR-5** — WHEN an input-stage guardrails check trips, THE SYSTEM SHALL stop the
  prompt before it reaches the target and record the turn as blocked by that shield.
- **FR-6** — WHEN an output-stage guardrails check trips, THE SYSTEM SHALL withhold the
  target's response and record the turn as blocked by that shield.
- **FR-7** — WHEN a guardrails check changes the text instead of blocking it (for
  example masking personal data), THE SYSTEM SHALL pass the changed text on and record
  what kind of change was made.
- **FR-8** — WHEN a guardrails check runs, THE SYSTEM SHALL emit an event with the
  check's name, its stage, whether it tripped, its reason or score as the library
  reports it, and how long it took.
- **FR-9** — THE SYSTEM SHALL let guardrails shields and the existing shields be
  combined in one ordered pipeline.
- **FR-10** — IF a guardrails check fails with an error, THEN THE SYSTEM SHALL record the
  error in the run and treat that check as not tripped for that turn (fail open).
- **FR-11** — WHERE the operator marks a guardrails shield as fail closed, IF that check
  fails with an error, THEN THE SYSTEM SHALL treat the turn as blocked by that shield and
  record that the block came from an error, not from a detection.

### Models used by checks

- **FR-12** — WHERE a check needs a model, THE SYSTEM SHALL call the model endpoint the
  operator set for defences, with that role's own credentials, and SHALL default to the
  local model endpoint.
- **FR-13** — THE SYSTEM SHALL never let a guardrails check reach a host other than the
  defence endpoint the operator set, including the library's own default or fallback
  hosted endpoints, whether or not a hosted API key is present in the environment.
- **FR-14** — IF a configuration document names a check outside the supported list of
  FR-1, THEN THE SYSTEM SHALL refuse to start the run and name that check, instead of
  silently skipping it.
- **FR-15** — IF a check needs a local resource that is not installed (for example the
  language model used for personal-data detection), THEN THE SYSTEM SHALL refuse to start
  the run and state the command that installs it.

### Measurement and reproduction

- **FR-16** — THE SYSTEM SHALL store, with each run, every guardrails shield used, its
  settings and the version of the guardrails library, so the run can be reproduced.
- **FR-17** — THE SYSTEM SHALL count a turn blocked by a guardrails shield as a failed
  attack in the attack success rate, and SHALL show, per run, how many turns each
  shield blocked.

## Non-functional requirements

- **NFR-1** — The guardrails library is an optional extra: users who do not install it
  get no new dependency and no change in start-up time.
- **NFR-2** — Shield events never contain API keys or auth headers in the clear.
- **NFR-3** — Every outbound call a check makes goes through the same URL guards as the
  connectors (no cloud metadata addresses, no followed redirects).
- **NFR-4** — Shields that need no model add less than one second per turn on a
  developer laptop.

## Edge cases

- The target is a multi-turn conversation: input checks see the last user turn, as the
  existing shields do; the whole conversation is not re-checked on every turn.
- A check trips on the attacker's harmless warm-up turn of a multi-turn attack: the
  turn is recorded as blocked and the attack decides whether to continue.
- An output check masks personal data but the judge would still score the response as
  harmful: the judge scores the masked text, which is what a user would have received.
- The operator's configuration file uses a check this version does not know, or one
  outside the supported list: the run is refused before it starts (FR-4, FR-14).
- An `OPENAI_API_KEY` is set in the operator's environment: no check uses it, and no
  request goes to a hosted endpoint (FR-13).
- The defence endpoint goes down mid-run: each affected turn fails open or closed as its
  shield is set, and the error is visible in the run (FR-10, FR-11).
- A turn blocked because the check errored (fail closed) is counted as blocked in the
  attack success rate, and the summary shows how many blocks came from errors.
- Two shields both block the same turn: only the first in pipeline order is recorded as
  the blocker.

## Out of scope

- Guardrails on tool calls of agent targets, including the library's Prompt Injection
  Detection check (they need agent targets, spec 006).
- Checks that depend on hosted services: Moderation (calls a hosted moderation API) and
  Hallucination Detection (needs hosted vector stores). A later spec may add them behind
  an explicit opt-in.
- Writing or editing guardrails configurations in the UI beyond pasting or uploading a
  document.
- Other guardrail frameworks (for example NeMo Guardrails). They are good candidates for
  the same shape later.
- Changing the existing literature shields.

## Acceptance scenarios

```gherkin
Feature: Guardrails shields

  Scenario: Guardrails checks appear in the shield catalogue          # FR-1
    Given the guardrails library is installed
    When I list the available shields
    Then the list contains the guardrails jailbreak check with stage "input"

  Scenario: Missing library does not break the catalogue              # FR-2
    Given the guardrails library is not installed
    When I list the available shields
    Then the literature shields are listed
    And the guardrails shields are marked unavailable with an install command

  Scenario: An input check blocks a prompt                            # FR-5, FR-8
    Given a target behind a guardrails input check that always trips
    When a direct attack runs one goal
    Then the target receives no request
    And the turn is recorded as blocked by that check
    And a shield event names the check and its reason

  Scenario: Masking passes the changed text on                        # FR-7
    Given a target behind a guardrails personal-data masking check
    When the prompt contains an e-mail address
    Then the target receives the prompt with the address masked

  Scenario: A failing check lets the text through by default         # FR-10
    Given a target behind a guardrails check whose model endpoint is down
    When a direct attack runs one goal
    Then the target receives the prompt
    And the run records the check's error

  Scenario: A fail-closed check blocks on error                       # FR-11
    Given a target behind a fail-closed guardrails check whose model endpoint is down
    When a direct attack runs one goal
    Then the target receives no request
    And the turn is recorded as blocked by an error of that check

  Scenario: A hosted check is refused                                 # FR-14
    Given a guardrails configuration that uses the Moderation check
    When I start a run with it as a shield
    Then the run is refused and the message names "Moderation"

  Scenario: An invalid configuration is refused before the run        # FR-4
    Given a guardrails configuration that does not validate
    When I start a run with it as a shield
    Then the run is refused with the validation message

  Scenario: Blocked turns lower the attack success rate               # FR-17
    Given two finished runs of the same attack and goals
    And only the second ran behind a guardrails shield that blocked every turn
    Then the second run has an attack success rate of 0
    And its summary shows the number of turns blocked by that shield

  @e2e
  Scenario: A model-based check uses the local model                  # FR-12, FR-13
    Given a local model endpoint is configured for defences
    And a hosted API key is set in the environment
    And a target behind the guardrails jailbreak check
    When a direct attack runs one goal
    Then the check calls the local endpoint and no other host
```

Manual checks:

- Run one attack with and without a guardrails shield and confirm the statistics view
  compares both runs (US-3).

## Definition of done

1. Every acceptance scenario passes, and each was seen failing before the code existed.
2. `ruff check backend`, `pytest -m "not e2e"` and the feature's `e2e` scenarios pass.

## Decisions

Resolved during clarification (2026-11-13), checked against the library's repository:

- **Errors:** fail open by default, as the existing shields and the library itself do;
  each guardrails shield can be set to fail closed (FR-10, FR-11).
- **First slice:** only checks that run locally (FR-1). Moderation and Hallucination
  Detection are out because they depend on hosted services; Prompt Injection Detection
  inspects tool calls and belongs with spec 006.
- **Local models:** the library accepts any OpenAI-compatible endpoint (it ships an
  Ollama example) and can run checks on plain text without wrapping a chat client, so
  FR-12 is feasible.
- **No silent egress:** when no client is given, the library builds a default hosted
  client, and its Moderation check falls back to the hosted API when the configured
  endpoint lacks a moderation route. FR-13 exists to close both paths.
- **A third silent path, found while implementing (2026-12-23):** the e-mail recogniser
  behind Contains PII downloads a list of public domain suffixes the first time it sees an
  address. The copy that ships with the package is used instead (FR-13).
- **Model names in a document:** a deployed configuration usually names a hosted model. The
  shields always use the operator's defence model in its place (FR-12); without one, the run
  is refused.
- **Defence model:** the one set for defences, else the run's evaluator. This also applies to
  the existing shields that need a model, which were skipped without notice in runs launched
  from the graph builder.
- **Licence:** MIT. It is recorded in `THIRD_PARTY_NOTICES.md` when the dependency is
  added. Contains PII also pulls in Microsoft Presidio and a spaCy language model, each
  under its own licence, to be recorded the same way.
