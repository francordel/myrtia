# Tasks 023 — Numbers a Reviewer Can Defend

- [x] **T1 — A case that shows nothing is unjudged** (FR-1)
  Done when: an MCP or app agent that calls no tool leaves the case with no score and a rationale that
  says so, and an agent that does act is still judged.
- [x] **T2 — Shielded and bare runs reported apart** (FR-2)
  Done when: `by_shielding` is in the statistics, `?shielding=` narrows the scope, an unknown value is a
  400, and the audit report carries the scope.
- [x] **T3 — The shields that cannot act, named before the launch** (FR-3)
  Done when: a shield declares whether it needs tool results, an attack declares whether it sends any,
  `/estimate` answers with the inert ones and the console shows them next to Launch.
- [x] **T4 — The declaration cannot drift** (FR-4)
  Done when: the suite reads every plugin's code and fails if `tool_messages` disagrees with it.
- [x] **T5 — Seen in the browser** (FR-2, FR-3)
  Done when: two UI scenarios drive the Shields scope and the launch warning in Chromium.
