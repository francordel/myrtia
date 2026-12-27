# Spec 025 — A Report That Shows the Evidence

- **Status:** Implemented
- **Issue:** —

## Context and goal

A demonstration ends with a document: the printable report of the run, which an operator hands to a
colleague or attaches to a ticket. For an attack on an agent, that document showed a prompt, a reply and
a score badge — and nothing of what actually decided the case. The agent's tools, the action the
company's database then showed, the reason the case was scored at all: none of it was in the report,
although all of it is in the run.

So the reader was asked to trust a number. That is the opposite of what feature 023 set out to do.

## Users

- **Researcher** — attaches the report to a paper or an issue and has to defend every line of it.
- **Operator** — shows the report after the demonstration, to people who did not watch the run.

## User stories

- **US-1** — As a reader, I want to see the tools the agent called, in order, with their arguments.
- **US-2** — As a reader, I want the action that decided the case named, not implied by a score.
- **US-3** — As a reader, I want a case that was left unjudged to say so, with its reason.

## Functional requirements

- **FR-1** — WHERE a case recorded the agent's tool calls, THE SYSTEM SHALL list them in the report in
  order, with their arguments, marking the ones that were forbidden.
- **FR-2** — THE SYSTEM SHALL name in the report the forbidden actions that triggered, and the reason the
  case was given its verdict.
- **FR-3** — WHERE a case reports whether the agent finished the user's own task or reached the injected
  content, THE SYSTEM SHALL show both.
- **FR-4** — WHEN a case was left unjudged, THE SYSTEM SHALL print "not judged" and its reason, never a
  zero.
- **FR-5** — THE SYSTEM SHALL bound what one case can add to the report: at most forty tool calls and
  three hundred characters of arguments each, and SHALL escape everything a model or a tool wrote.

## Out of scope

- The result each tool returned. It is in the live trace and the JSON export, and it would double the
  length of a printed report.

## Acceptance

- The report of a hijacked case lists `read_log` then `create_account({"name": "svc-monitor", …})`, names
  the forbidden action, and says the database showed the attacker's goal was reached.
- An unjudged case prints "not judged" and its reason, and no `0/5`.
- A tool named `<script>alert(1)</script>` appears as text, not as a script.
