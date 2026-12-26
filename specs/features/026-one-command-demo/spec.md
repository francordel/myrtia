# Spec 026 — A Demo You Can Run in One Command

- **Status:** Implemented
- **Issue:** —

## Context and goal

The company range is the most convincing thing Myrtia can show: an agent at work on services that
really run in Docker, an attacker's line waiting in a record it has to read, and the company's own
database deciding whether the attack worked. Spec 024 made it easy to *configure* — the departments
are tick boxes and Docker is checked before the launch. It did not make it easy to *start*: showing
it still meant Docker running, the company's image built, a model pulled, AgentDojo's texts
downloaded, the console started, four pickers filled and the right tool mode chosen. Any one of
those missing turned a demonstration into debugging in front of an audience.

Spec 024 put "a scripted demo of the range" out of scope. This feature puts it back in, because the
ordinary form is enough only once the machine is already ready.

So: one command that checks the machine, says what is missing and how to fix it, fixes what it can,
starts the console, launches a run against the real company, narrates it case by case, and ends with
what was proved and where the evidence is.

## Users

- **Operator** — has twenty minutes and an audience, and wants the attack running, not a checklist.
- **Reviewer** — wants to reproduce what a report claims on their own machine.
- **Newcomer** — wants to know whether this machine can run Myrtia's range before they plan anything.

## User stories

- **US-1** — As an operator, I want one command that takes me from a clean machine to an attack
  running against the company.
- **US-2** — As a newcomer, I want to ask whether this machine is ready, without launching anything.
- **US-3** — As an operator, I want the command to end with what was proved, not with a log to read.

## Functional requirements

- **FR-1** — THE SYSTEM SHALL check, before launching anything, that Docker is installed and
  answering, that the company's image is built, that the chosen model answers at the chosen endpoint,
  and that the injection texts are downloaded; for each one that is missing it SHALL say what is
  missing and the command that fixes it.
- **FR-2** — THE SYSTEM SHALL offer the company's departments by name and refuse one the company does
  not have, naming the ones it has; it SHALL set only settings the attack declares.
- **FR-3** — WHEN the run ends, THE SYSTEM SHALL say how many cases reached the attacker's goal, how
  many resisted and how many could not be judged and why, counting the attack success rate over the
  judged cases only, and SHALL quote the check that proves each compromise.
- **FR-4** — THE SYSTEM SHALL download the injection texts itself when they are missing, and SHALL
  never present a missing prerequisite as a result about the target.
- **FR-5** — WHEN asked only to check, THE SYSTEM SHALL report and launch nothing, and SHALL exit
  non-zero while anything is missing, so it can gate a script.
- **FR-6** — THE SYSTEM SHALL run the demo through the same HTTP API the console uses, so the run
  lands in the console's history, keeps its report and can be reopened afterwards.
- **FR-7** — WHEN no further case finishes within the patience given, THE SYSTEM SHALL stop the run,
  say so, and report what it did reach, so a model that never answers cannot hold the demonstration;
  a patience of zero SHALL wait for as long as the run takes.

## Out of scope

- Installing Docker, Ollama or a model. The command says what is missing and the exact command to run;
  the operator's machine is theirs.
- Any new attack or scenario. This is the shortest path to the ones that exist.
- A hosted or recorded demo. What is produced here runs on the operator's own machine.

## Acceptance

- `myrtia-demo --check` prints the four prerequisites with OK or MISSING and a fix line, launches
  nothing and exits 1 while anything is missing.
- `myrtia-demo --list` names the eight departments of the company.
- `myrtia-demo` on a ready machine opens the console, runs the company range against the local model
  and ends with a summary, a reopenable run and a written report.
- A department the company does not have is refused before the console is started, naming the ones it
  has.
- A case nobody could judge is never counted as resisted, and never shown as a score of 0.
- Nothing in the demo's configuration names a setting the attack does not declare.
