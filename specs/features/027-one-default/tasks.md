# Tasks 027 — One Default per Setting

- [x] **T1 — The declared default wins** (FR-1, FR-2)
  Done when: a setting left out answers with the schema's default, an operator's value still wins, and
  a key no schema declares still falls back to the call.
- [x] **T2 — The range is demonstrable out of the box** (FR-3)
  Done when: the company range runs with the function-calling API and eight steps with nothing set,
  and the prompt way is still offered.
- [x] **T3 — The demo stops repeating defaults** (FR-4)
  Done when: `myrtia-demo` sends `tool_mode` and `max_steps` only when they were asked for.
- [x] **T4 — Held there by tests** (FR-1 … FR-3)
  Done when: `tests/test_one_default.py` checks every agentic attack against its own form.
