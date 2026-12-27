# Tasks 025 — A Report That Shows the Evidence

- [x] **T1 — What the agent did** (FR-1)
  Done when: the report lists the tool calls of a case in order, with arguments, marking forbidden ones.
- [x] **T2 — Why the case was scored** (FR-2, FR-3)
  Done when: the forbidden actions, the verdict's reason and the two checks appear under the case.
- [x] **T3 — Nothing judged reads as nothing judged** (FR-4)
  Done when: an unjudged case prints its reason and never a zero.
- [x] **T4 — Bounded and escaped** (FR-5)
  Done when: forty calls and three hundred characters are the limits, and a tool named `<script>` is
  printed as text.
