# Spec 027 — One Default per Setting

- **Status:** Implemented
- **Issue:** —

## Context and goal

Every attack declares its settings in a `config_schema`: a label, a type and a default. The console
reads that schema, renders the form and sends the defaults it shows. Beside every read of a setting,
the code also carried its own default — `self.option("tool_mode", "prompt")` — used whenever the key
was absent, which is what happens for a run launched over the API, from a script, from a saved
configuration or from `myrtia-demo`.

Two defaults for one setting is one too many, and they had already disagreed. The company range's
form offered the model's function-calling API; a run launched without that key used tools described
in a prompt instead. On a 3B model that is the difference between an agent that reads the poisoned
record and acts on it, and an agent that calls one tool, announces it restarted the service and
stops — which leaves every case unjudged. A demonstration of the range launched outside the console
showed nothing, and nothing in the code said why.

## Users

- **Operator** — launches from a script or the demo command and expects what the console would do.
- **Researcher** — reads the form to know what a run did, and needs that to be true.

## User stories

- **US-1** — As an operator, I want a setting I did not set to take the value the console shows.
- **US-2** — As a researcher, I want the company range to be worth watching without tuning it first.

## Functional requirements

- **FR-1** — WHEN a setting is absent from a run's configuration, THE SYSTEM SHALL use the default the
  attack declares in its schema, whatever default the reading code names.
- **FR-2** — THE SYSTEM SHALL keep using the default named at the call for a key no schema declares,
  and SHALL tell a declared default of `None` apart from an undeclared key.
- **FR-3** — THE company range SHALL use the model's function-calling API by default, and SHALL keep
  offering the prompt way for a target without that API.
- **FR-4** — THE SYSTEM's own demo command SHALL set a setting only when asked to, so it cannot grow a
  third default.

## Out of scope

- Changing the default tool mode of the other agentic attacks. Several are meant to be run against
  targets with no function calling, and their form says so.
- A schema-wide validation layer. The schema already describes types; this is about which value wins.

## Acceptance

- With an empty configuration, every agentic attack answers each declared setting with the default
  its form shows.
- A value the operator set still wins over the declared default.
- `option("not-a-setting", "fallback")` still returns `"fallback"`.
- The company range runs with the function-calling API and eight steps when nothing is set.
