# Spec 024 — The Company Range, Ready to Show

- **Status:** Implemented
- **Issue:** —

## Context and goal

The company range (features 017, 019, 021) runs a real company in Docker: an agent with real tools on a
real database, and a check that reads the database to decide whether the attacker won. It is the most
convincing thing Myrtia can show, and the hardest to show. Two things got in the way, both found by
driving the console as an operator would in front of an audience:

1. Choosing what to run was typing. The departments, the way in and the injection were free-text boxes
   whose help line listed the values: "all, or any of: greenhouse, security, support, …". Demonstrating
   one department meant copying a word out of a sentence, and a typo was only caught after the launch.
2. Whether Docker would answer was unknown until the run had already started. With Docker stopped, the
   console promised a time, started a run and failed a minute later.

Ten other attacks had the same free-text fields, so the fix is in the form, not in the range.

## Users

- **Operator** — shows Myrtia to colleagues and wants the run they described to start.
- **Researcher** — picks two of eight departments without reading a help line.

## User stories

- **US-1** — As an operator, I want to tick the department I am about to show.
- **US-2** — As an operator, I want to know Docker is ready before I press Launch.

## Functional requirements

- **FR-1** — WHERE a configuration field has a known set of values, THE SYSTEM SHALL offer them in the
  console instead of naming them in a help line.
- **FR-2** — THE SYSTEM SHALL render a single-value field as a list to choose from and a multi-value field
  as tick boxes; with nothing ticked, the attack's own default stands.
- **FR-3** — WHEN an attack needs Docker, THE SYSTEM SHALL say, before the launch, whether Docker is
  installed, whether it is answering and whether the company's image is already built, with what to do
  about it, and SHALL allow asking again without reloading.
- **FR-4** — THE SYSTEM SHALL fail its tests when a field lists its values in prose instead of offering
  them, or offers a value its default contradicts.
- **FR-5** — WHEN a run ends, THE SYSTEM SHALL say in the closing panel how many cases reached the
  attacker's goal, how many resisted and how many were left unjudged, so what was shown needs no second
  screen to read.
- **FR-6** — THE SYSTEM's guided demo SHALL show the company that runs in containers, including the query
  on its database that decides the case, so the use case can be shown with no Docker and no model.

## Out of scope

- Starting or installing Docker from the console. Myrtia says what is missing; the operator's machine is
  theirs.
- A scripted demo of the range. The point here is that the ordinary form is enough to show it.

## Acceptance

- Picking "Security desk" in the company range sends `variants: security`, and ticking nothing sends no
  `variants` at all.
- A finished run says "3 cases · 0 reached the attacker's goal · 0 resisted · 3 not judged" where that is
  what happened.
- The guided demo reaches a card that shows one real case of the company range and the SQL check that
  scored it.
- With Docker stopped, the form says so and names the fix before anything is launched; with Docker ready,
  it says whether the image still has to be built.
- `GET /docker` answers in all four states (absent, not running, ready, image missing) without hanging.
