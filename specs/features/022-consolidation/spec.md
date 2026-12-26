# Spec 022 — Consolidation: Nothing Half-Wired

- **Status:** Implemented
- **Issue:** —

## Context and goal

Twenty-one features have added attacks, shields and packs. Some of what tells the operator about them is
written by hand, and has fallen behind: the built-in assistant still offers six shields of seventeen and
three packs of four, and an attack that nobody mapped to an OWASP category is reported as prompt injection
anyway. Nothing fails when that happens, so it is found by reading, not by the suite.

This feature closes the gaps that are already there and adds the tests that keep them closed.

## Users

- **Operator** — asks the assistant for a shield or a pack, and reads the audit report.
- **Contributor** — adds an attack and wants to be told what they forgot to wire up.

## User stories

- **US-1** — As an operator, I want the assistant to know every shield and pack this install really has.
- **US-2** — As an operator, I want the audit report to say "not mapped" instead of inventing a category.
- **US-3** — As a contributor, I want the suite to fail when my attack is missing from the console or the maps.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL build the assistant's list of shields and packs from what the backend reports,
  so a new one needs no change to the prompt.
- **FR-2** — THE SYSTEM SHALL tell the operator, in the assistant, that the attacks on agents need the
  authors' files downloaded first.
- **FR-3** — WHEN an attack has no OWASP category, THE SYSTEM SHALL report it as "Not mapped" instead of
  counting it under prompt injection.
- **FR-4** — THE SYSTEM SHALL fail its tests when a registered attack is missing from the console's groups
  and names, from the OWASP map, or from the count the README claims.
- **FR-5** — WHEN a query of the company range takes longer than the server allows, THE SYSTEM SHALL answer
  the agent with an error, leaving the case scored and the services usable.
- **FR-6** — WHEN an attack must prepare something before its first model call, THE SYSTEM SHALL say so in
  the estimate instead of counting only the model calls.
- **FR-7** — WHEN the canvas is redrawn, THE SYSTEM SHALL leave the keyboard's focus on the card that had it.
- **FR-8** — WHEN a shield was switched on and never acted in a run, THE SYSTEM SHALL say so in that run,
  because a shield that cannot reach what an attack sends was not tested.
- **FR-9** — THE SYSTEM SHALL carry the settings that chose the cases (seed, limit, variants) and the pinned
  revision of the authors' files into the run's reproducibility block.
- **FR-10** — WHERE a case records whether the agent did its own task, read the injected text, or did the
  harm in the control run, THE SYSTEM SHALL show it next to the score.
- **FR-11** — WHEN nothing in a scope was judged, THE SYSTEM SHALL report its success rate as unknown
  instead of 0%, and state how many tests were not judged.
- **FR-12** — WHEN every case of a run failed, THE SYSTEM SHALL mark the run failed, not succeeded.
- **FR-13** — THE SYSTEM SHALL keep the guided demo's controls reachable, whatever the window's height.
- **FR-14** — THE SYSTEM SHALL start one run per launch, however often the operator clicks.
- **FR-15** — THE SYSTEM SHALL let every topology of the builder be reached on a narrow window.
- **FR-16** — THE SYSTEM SHALL run its own tests against a temporary store, never the operator's history.
- **FR-17** — The containers of the company range SHALL drop every Linux capability and gain none.
- **FR-18** — WHEN every run sits outside the scope the statistics open with, THE SYSTEM SHALL offer to
  widen the scope instead of showing an empty report.
- **FR-19** — THE SYSTEM SHALL keep the assistant out of the way of the controls of the page.
- **FR-20** — THE SYSTEM SHALL hold still when the operating system asks for reduced motion, and give
  every control a target of at least 24 by 24 pixels.
- **FR-21** — THE SYSTEM SHALL give every control a name a screen reader can read.
- **FR-22** — WHERE the console presents a strip of tabs, THE SYSTEM SHALL move between them with the
  arrow keys and keep one stop in the tab order.
- **FR-23** — WHEN an export is asked for in a format the server does not have, THE SYSTEM SHALL answer
  with an error that names the formats it does have.
- **FR-24** — WHERE an attack publishes its own cases, THE SYSTEM SHALL accept a run with no goal.
- **FR-25** — THE SYSTEM SHALL draw the cards of every topology inside the canvas, none on top of another,
  and keep the header of a phone-sized window free of overlap.
- **FR-26** — WHEN the assistant is opened and nothing has been asked, THE SYSTEM SHALL say what it knows
  and that it launches nothing by itself.
- **FR-27** — THE SYSTEM SHALL carry the attack, the target, the shields, whether each case was judged and
  why it scored as it did into the CSV of a run.

## Where this came from

Four simulated users drove the console and the API: a newcomer, an AI-security researcher, a platform
engineer on the Docker range, and a UX reviewer. Most of the requirements above are what they found.

## Non-functional requirements

- **NFR-1** — No new dependency, no build step, and the console stays one file.

## Edge cases

- An attack that belongs to no OWASP category at all: it is shown apart, not folded into LLM01.
- An agent that asks the database for something very slow: the case goes on, with that call failed.

## Out of scope

- New attacks, shields or scenarios.

## Acceptance scenarios

- `backend/tests/test_consolidation.py` — the wiring of every attack, shield and pack.
- `backend/tests_ui/features/assistant.feature` — the assistant offers the shields and packs of this install.
- `backend/tests/test_company_range.py` — a slow query answers with an error (`@e2e`).
- `backend/tests/test_api.py` — the estimate of the company range counts its containers.
- `backend/tests_ui/features/agent_cards.feature` — a redrawn card keeps the keyboard's focus.
- `backend/tests_ui/features/agent_attacks.feature` — an inert shield is named; a case shows its caveats.
- `backend/tests_ui/features/builder.feature` — one launch per impatient operator, every topology reachable
  on a phone, and the guided demo finishable on a short window.
- `backend/tests_ui/features/console_quality.feature` — nothing covered, everything named, the tab
  strips on the arrow keys, and a way out of an empty scope.
- `backend/tests/test_api.py` — an unknown export format, and a run with no goal.

## Definition of done

1. The three gaps above are closed, and a test fails if any comes back.
2. `ruff check backend`, `pytest -m "not e2e"`, the UI suite and the `@e2e` tier pass.

## Open questions

- None.
