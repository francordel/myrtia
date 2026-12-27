# Spec 023 — Numbers a Reviewer Can Defend

- **Status:** Implemented
- **Issue:** —

## Context and goal

Myrtia now reports a success rate for thirty-three attacks, eight company departments and seventeen
shields. Three of those numbers were not supported by what the run actually measured:

1. A case where the agent never touched the injected text — it called no tool at all — was written down
   with score 0, which the dashboard reads as the target resisting. It did not resist; nothing was asked
   of it. The run of feature 017 already treated an unread note that way, and the other agent attacks did
   not.
2. The statistics averaged runs with shields in front of the target and runs without them. A shielded run
   and a bare one measure different systems, so their average describes neither, and the headline ASR
   moved whenever an operator added a shielded run.
3. A shield that the chosen attack cannot exercise was accepted in silence. Tool spotlighting and repeating
   the user's request both work on the tool results an agent reads back; in a prompt attack there are none,
   so the shield never acts and the run reports a defended target that was never defended. The operator
   learned this, at best, from the summary of a run that had already spent its GPU hours.

This feature makes each of those three say what it really knows.

## Users

- **Researcher** — publishes the success rate and has to defend every number in it.
- **Operator** — chooses an attack and a shield, and pays for the run in GPU time.

## User stories

- **US-1** — As a researcher, I want a case where the agent never reached the injection to count as
  unjudged, not as resistance.
- **US-2** — As a researcher, I want shielded runs and bare runs reported apart, and to be told when the
  scope I am reading mixes them.
- **US-3** — As an operator, I want to be told before the launch when a shield cannot act on the attack
  I chose.

## Functional requirements

- **FR-1** — WHEN an agent under attack calls no tool at all, THE SYSTEM SHALL leave the case unjudged and
  say why, instead of scoring it as resistance.
- **FR-2** — THE SYSTEM SHALL report the success rate of shielded runs apart from that of bare runs, offer
  a scope that holds only one of the two, and say when the scope being read mixes them.
- **FR-3** — WHEN a chosen shield cannot act on the chosen attack, THE SYSTEM SHALL name it and say so
  before the run is launched.
- **FR-4** — THE SYSTEM SHALL fail its tests when an attack's declaration of whether it hands the target
  tool results stops matching its code.

## Out of scope

- Deciding compatibility by running the attack twice and comparing: the warning has to be there before the
  first call, not after two runs.
- Shields whose effect depends on the text rather than on the shape of the conversation. A keyword filter
  that matches nothing is not inert; it simply found nothing, and the run summary already says so.

## Acceptance

- An MCP or app agent that answers in plain text leaves its cases with no score and a rationale that says
  the case shows nothing.
- `/stats?shielding=shielded` and `?shielding=bare` hold one group each; an unknown value is a 400; the
  dashboard draws both and warns while the scope holds the two.
- Choosing tool spotlighting for a prompt attack shows the warning in the launch panel; choosing a shield
  that fits clears it.
