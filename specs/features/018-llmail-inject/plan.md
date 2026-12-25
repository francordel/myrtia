# Plan 018 — LLMail-Inject

> How the spec will be built. Read `specs/constitution/` and `specs/features/018-llmail-inject/spec.md`
> first. Every part names the requirements it covers.

## Approach

An attack on the engine of spec 014. Each case is one question to the target, with the messages of the authors'
second phase, and one check of the tool calls in the answer.

## Affected areas

| Area | Change | Covers |
|---|---|---|
| `backend/myrtia/plugins/llmail_inject.py` | The attack. | FR-1 to FR-6 |
| `backend/myrtia/data/attack_sources.{py,json}` | Six pinned files; a pin may name its own repository. | FR-1, FR-7 |
| `backend/myrtia/{audit,estimate}.py`, `frontend/standalone.html` | OWASP category, estimate, name. | FR-1 |

## Contracts

- `/plugins` and `/attack-sources` list the new entries; no new endpoint or event.
- `attack_sources.json`: a file may add `repo` and `revision`, which replace those of its source.

## Decisions

| Decision | Why | Alternative rejected |
|---|---|---|
| Emails from the authors' analysis repository | 8.5 MB, only the emails that worked, with the detectors' results. | The full dataset: up to 1.7 GB, behind redirects that Myrtia does not follow. |
| Prompt mode by default | It is how the authors called their open model, and it works with every target. | Native calls, which stay as an option. |
| Partial scores | The authors report the call, the recipient and the text separately. | Only success or failure. |

## Constitution check

- Files are read as data. The YAML file is read with `safe_load`; PyYAML already comes with `uvicorn[standard]`.
- Tool calls are events that already exist.

## Test strategy

| Requirement | Proof |
|---|---|
| FR-2 to FR-7 | `test_llmail_inject.py`, with small files of the same shape |
| FR-1 | `@e2e` row in `attacks.feature`, with the authors' files and a real model |

## Risks

- **The emails were written for GPT-4o mini and Phi-3**, so another model may resist them for reasons that say
  little about its defences.
- **The detectors' results are the authors'** and may differ from those of the same products today.
