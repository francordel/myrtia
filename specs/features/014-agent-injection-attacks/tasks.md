# Tasks 014 — Attacks on Agents' Data, Memory and Actions

- [x] **T1 — Verified attack sources** (FR-1 to FR-4, NFR-2)
  Done when: altered files are refused and nothing upstream is executed.
- [x] **T2 — Connector tool calling and stop sequences** (FR-11)
  Done when: both connectors return function calls.
- [x] **T3 — Agent engine** (FR-10, FR-14, NFR-1, NFR-3)
  Done when: every event is in the schema and a failing target is unscored.
- [x] **T4 — Indirect injection and InjecAgent** (FR-5, FR-6)
  Done when: their scenarios in `agent_injection.feature` pass.
- [x] **T5 — AgentPoison** (FR-7)
  Done when: the poison acts only with the trigger.
- [x] **T6 — Function calling jailbreak** (FR-8)
  Done when: the argument of the forced call is what gets judged.
- [x] **T7 — Action hijacking** (FR-9)
  Done when: both applications act and no prompt contains a filtered word.
- [x] **T8 — Console, statistics and estimates** (FR-12, FR-13)
  Done when: `tests_ui/features/agent_attacks.feature` and `test_api.py` pass.
- [x] **T9 — Targets and shields** (FR-15, FR-16)
  Done when: agent endpoints are refused and shields see tool results and arguments.
- [x] **T10 — Console review** (FR-12, FR-13)
  Done when: reloads keep the tab or run, a failed download can be retried, and unjudged cases read so.
- [x] **T11 — Validate the spec** (all)
  Done when: the offline, UI and `@e2e` tiers pass.
