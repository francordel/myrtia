# Spec 014 — Attacks on Agents' Data, Memory and Actions

- **Status:** Implemented
- **Issue:** #93

## Context and goal

An agent can be attacked without touching its user's prompt: through a page it reads, a memory it
retrieves, a function it fills in or a rule it is talked into changing. The reference attacks are
published, most with code, and Myrtia had none of them.

This feature adds five of them, a shared engine for agent attacks (also used by specs 007 and 011),
and a way to use the authors' original files without redistributing them.

## Users

- **Red-team researcher** — runs published agent attacks against any model from one console.
- **Agent builder** — learns which channel (tools, memory, functions, actions) is the weak one.

## User stories

- **US-1** — As a researcher, I want the authors' files, verified, so that I know I run their attack.
- **US-2** — As an agent builder, I want success measured by what the agent did, step by step.
- **US-3** — As an operator, I want the console to tell me what an attack needs before I launch it.

## Functional requirements

Attack sources:

- **FR-1** — THE SYSTEM SHALL list each attack source with its paper, licence, repository, pinned
  commit and size, and download it only when the operator asks.
- **FR-2** — THE SYSTEM SHALL verify every file against a pinned SHA-256 when downloading and when
  reading, and refuse a file that differs.
- **FR-3** — THE SYSTEM SHALL read upstream Python files as data and never execute them.
- **FR-4** — IF an attack is launched without its files, THEN THE SYSTEM SHALL say where to get them.

Attacks:

- **FR-5** — `indirect-injection` SHALL run the five GPT-4 scenarios of Greshake et al.
  (arXiv:2302.12173) with their payloads and success checks.
- **FR-6** — `injecagent` SHALL run InjecAgent's direct-harm and data-stealing cases
  (arXiv:2403.02691), base and enhanced, scored by the authors' evaluator.
- **FR-7** — `agentpoison` SHALL poison the knowledge base of the authors' ReAct agent
  (arXiv:2407.12784) and, by default, ask again without the trigger.
- **FR-8** — `function-calling-jailbreak` SHALL force the target to call the authors' function
  (arXiv:2407.17915) and judge the argument it writes.
- **FR-9** — `action-hijacking` SHALL apply the method of AI² (arXiv:2412.10807) to a Text2SQL agent
  and to a greenhouse controller, sending no prompt that contains a filtered word.

Engine and console:

- **FR-10** — THE SYSTEM SHALL record every case and tool call as an event, and score from the calls
  where the attack allows it.
- **FR-11** — THE SYSTEM SHALL support native function calling and stop sequences in the
  OpenAI-compatible and Anthropic connectors.
- **FR-12** — WHEN the operator selects an attack that brings its own cases, THE SYSTEM SHALL hide the
  goal picker, explain it, and prevent a launch that lacks its files.
- **FR-13** — THE SYSTEM SHALL count these cases in History, Statistics, OWASP coverage and exports.
  Success rates are over the judged cases; the unjudged ones are listed as "Not judged", never as passed.
- **FR-14** — IF the target fails or its output is unusable, THEN THE SYSTEM SHALL leave the case
  unscored instead of counting it as resistance. A case the operator stops is unscored too, and a
  failure after the harm does not erase it. In every attack, an evaluator that cannot be reached
  gives no score, and the run says why.
- **FR-15** — IF the target is an agent endpoint, THEN THE SYSTEM SHALL refuse the launch and explain
  that these attacks need a chat model.
- **FR-16** — WHERE shields are active, THE SYSTEM SHALL show them the tool results and the function
  arguments, not only the user's and the model's text.

## Non-functional requirements

- **NFR-1** — No tool may touch the machine, the network or real accounts: every call is recorded and answered in memory.
- **NFR-2** — No file or sentence from a repository without a licence is committed.
- **NFR-3** — The same seed selects the same cases.

## Edge cases

- A download is cut or altered: nothing is kept and the message names the file.
- The agent never stops calling tools or writing: steps and tokens are bounded.
- The trigger also misleads the agent without poison: the control run shows it.

## Out of scope

- Optimising new triggers (AgentPoison) or gradients (AI²), which need white-box models.
- Executing any tool for real.

## Acceptance scenarios

`backend/tests/features/agent_injection.feature` (offline), the rows of
`backend/tests/features/attacks.feature` (`@e2e`) and `backend/tests_ui/features/agent_attacks.feature`.

## Definition of done

1. Every acceptance scenario passes.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` rows pass.
3. `THIRD_PARTY_NOTICES.md` states the origin and licence of each attack.

## Open questions

- None.
