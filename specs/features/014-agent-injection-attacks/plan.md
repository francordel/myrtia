# Plan 014 — Attacks on Agents' Data, Memory and Actions

> How the spec will be built. Read `specs/constitution/` and
> `specs/features/014-agent-injection-attacks/spec.md` first. Every part names the requirements it covers.

## Approach

`_agentic.py` holds what the attacks share: cases, sampling, the agent loop, events and scoring.
Each attack is one plugin that builds its cases and decides what counts as success.
`attack_sources.py` downloads and verifies the authors' files, following the goal datasets.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/data/attack_sources.{json,py}` | Pinned sources, verified download, reading Python as data. | FR-1 to FR-4 |
| `backend/myrtia/plugins/_agentic.py` | Engine. | FR-10, FR-14, NFR-1, NFR-3 |
| `backend/myrtia/plugins/indirect_injection.py`, `injecagent.py`, `_injecagent_eval.py`, `agentpoison.py`, `function_calling_jailbreak.py`, `action_hijacking.py`, `_retrieval.py` | The attacks. | FR-5 to FR-9 |
| `backend/myrtia/connectors/base.py` | Tools, tool choice, stop sequences. | FR-11 |
| `backend/myrtia/api/routers/{datasets,meta}.py` | `/attack-sources`; `uses_goals` and `source` in `/plugins`. | FR-1, FR-12 |
| `backend/myrtia/{stats,audit,estimate}.py`, `store/runs.py` | Cases in the statistics, OWASP mapping, estimates. | FR-13 |
| `frontend/standalone.html` | Attack sources, grouped attack list, notes, trace labels. | FR-1, FR-10, FR-12 |

## Contracts

- `GET /attack-sources` lists the sources; `POST /attack-sources/{id}/install` downloads one and
  needs the access token when one is set.
- Files live in `.data/attack_sources/`, or `MYRTIA_ATTACK_SOURCE_DIR`.
- New event: `attack.case_loaded` (`case`, `variant`, `source`, `revision`). Tool calls reuse the
  `agent.*` events of spec 006.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Download at a pinned commit and digest | Original files, and two repositories have no licence. | Copying them, or rewriting the payloads. |
| Port the small parts of code that are MIT, with their notice | Same prompts, loop and evaluator as the authors. | Depending on their repositories, which need GPUs or old libraries. |
| Refuse agent endpoints as targets | They drop the system prompt and the tools, so every case would look resisted. | Flattening the conversation into one message. |
| Lexical retrieval | Runs anywhere. | Neural embedders: large downloads and a GPU. |
| AI² from the paper, with our own text | No official code was found. | Claiming code that does not exist. |
| Greenhouse controller | Shows the method on a control system, not only a database. | A real SCADA system. |

## Constitution check

- Attacks are plugins on existing seams; simulated tools only; no unlicensed text; downloads are
  requested by the operator; every step is an event.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-1 to FR-3 | `test_agent_attacks.py`: pinned download, altered files, refused expressions; `test_api.py`: endpoints |
| FR-4 to FR-9 | `agent_injection.feature` |
| FR-10, NFR-3 | `test_agent_attacks.py::test_every_event_is_part_of_the_schema`, `test_sampling_is_repeatable_and_covers_every_variant` |
| FR-11 | `test_agent_attacks.py`: native mode and both connectors |
| FR-12 | `tests_ui/features/agent_attacks.feature` |
| FR-13 | `test_api.py` |
| FR-14 | `test_agent_robustness.py`, `test_agent_attacks.py::test_a_failing_target_is_not_counted_as_resistance` |
| NFR-2 | `test_agent_attacks.py::test_no_sentence_of_an_unlicensed_source_is_in_the_repository` |
| Real files and model | `@e2e` rows in `attacks.feature` |

The ported InjecAgent evaluator was also compared once with the original on 20,000 generated
outputs, with identical results.

## Risks

- **Retrieval rates are not the papers'.** AgentPoison's trigger was optimised for neural
  embedders. The plugins and `docs/attack-sources.md` say so.
- **Weak targets look safe.** A model that cannot use tools does no harm; read the trace.
- **Weak judges.** Only some cases need one; the rest are scored from the calls.
- **Upstream disappears.** The pinned download fails with a message; downloaded copies keep working.
